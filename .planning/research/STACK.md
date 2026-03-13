# Stack Research

**Domain:** Analysis Tooling additions — cross-variant comparison, CSV/JSON export, Jupyter notebooks, parameter sweep runner — on top of the existing attractor state research platform (v2.1 milestone)
**Researched:** 2026-03-13
**Confidence:** HIGH (all new library claims verified against installed package sources and conda environment; stdlib capabilities verified at runtime)

---

## Executive Finding

**Three new direct dependencies required: `pandas`, `matplotlib`, and `jupyterlab` (+ `ipykernel` as Jupyter kernel glue).** Everything else — CSV/JSON export, cross-variant comparison logic, parameter sweep runner, and calibration utilities — is implementable with either the existing stack or Python stdlib.

The previous milestone STACK.md concluded "no new dependencies" for V2; that held because V2 was pure pipeline. v2.1 adds analysis/visualization capabilities that genuinely require new libraries. The additions are minimal and well-scoped.

---

## Existing Stack (Locked — Do Not Change)

Pinned versions from `uv.lock`. All v2.1 features integrate with these unchanged.

| Package | Pinned Version | v2.1 Role |
|---------|---------------|-----------|
| inspect-ai | 0.3.183 | No changes — pipeline unchanged |
| pydantic | 2.12.5 | `RunManifest.model_dump()` and `RunMetrics.model_dump()` drive export flattening |
| click | 8.2.1 | New `export` and `sweep` subcommands added to CLI group |
| rich | 14.3.3 | Cross-variant comparison table rendering, sweep progress display |
| sentence-transformers | 5.2.3 | No changes — metrics computation unchanged |
| ruptures | 1.1.10 | No changes |
| scikit-learn | 1.8.0 | No changes |
| numpy | 2.4.2 | Already in venv as transitive dep of sentence-transformers; used by analysis code |
| scipy | 1.17.1 | Already in venv as transitive dep; available for statistical tests if needed |
| PyYAML | 6.0 | Sweep grid configs are YAML files, same loader pattern as experiments |
| python-dotenv | 1.0 | No changes |

---

## New Dependencies for v2.1

### Core New Libraries

| Technology | Version | Purpose | Why Recommended |
|------------|---------|---------|-----------------|
| pandas | >=2.2 | DataFrame export to CSV/JSON, cross-variant comparison aggregation | Standard for structured tabular research data in Python; `RunMetrics` + `RunManifest` flatten naturally to DataFrames. Verified: pandas 3.0.0 available in environment (miniconda), 2.2.3 in system Python. Pin `>=2.2` to allow uv to resolve against Python 3.13 |
| matplotlib | >=3.9 | Static plots in Jupyter notebooks (attractor rate bar charts, metric distributions, per-step trajectory traces) | Already available in system environment (3.10.8 in conda, 3.10.3 in system Python). Ships with seaborn as dependent. Zero-configuration static output for notebook cells. Pin `>=3.9` |
| jupyterlab | >=4.3 | Interactive notebook environment for analysis notebooks | JupyterLab 4.x is the current stable series (4.5.2 verified in conda). Notebook 7.x co-installs as classic fallback. Research workflow needs a working kernel+interface, not just `nbformat`. Pin `>=4.3` |
| ipykernel | >=6.29 | Registers the project's venv as a Jupyter kernel | Required so notebooks can `import attractor` from within JupyterLab. ipykernel 7.1.0 verified in conda. Pin `>=6.29` |

### Supporting Libraries (stdlib — No Install Needed)

| Library | Source | Purpose | Notes |
|---------|--------|---------|-------|
| `csv` | stdlib | CSV writer for `export` command fallback (no pandas dep for CLI) | Always available. Used when pandas not needed for simple dumps |
| `json` | stdlib | JSON export, run manifest loading, metrics.json reading | Already used throughout codebase |
| `statistics` | stdlib | Mean, stdev, median for cross-variant comparison summary stats | `statistics.mean()`, `statistics.stdev()` cover all aggregation needs |
| `itertools` | stdlib | Grid product generation for sweep runner | `itertools.product(roles, modes, depths)` produces 48-cell V2 grid |
| `pathlib` | stdlib | Run directory traversal for export and comparison | Already used throughout |
| `concurrent.futures` | stdlib | Optional: parallel cell execution in sweep runner | `ProcessPoolExecutor` for embarrassingly parallel grid cells; defer if complexity not needed |

---

## New Dependencies NOT Required (Explicitly Rejected)

| Avoid | Why | Use Instead |
|-------|-----|-------------|
| `polars` | No advantage over pandas at this data scale (≤48 runs × ~50 rows each). Adds a second DataFrame library to a research codebase that already has pandas for notebooks. | `pandas` for DataFrames, `statistics` stdlib for simple aggregations |
| `seaborn` as direct dep | Already available as matplotlib companion in the environment; but seaborn adds complexity and import overhead for what are essentially bar charts and scatter plots. The notebook starters should use `matplotlib.pyplot` directly. | `matplotlib.pyplot` for all plots in starter notebooks |
| `plotly` or `altair` | Interactive HTML plots are not needed — notebooks with static matplotlib are sufficient for the research workflow. Out of scope per PROJECT.md. | `matplotlib` static plots |
| `dask` or `ray` | Grid sweep is 48 cells maximum. Parallelism via `concurrent.futures.ProcessPoolExecutor` (stdlib) is sufficient. | `itertools.product` + sequential `ExperimentRunner.run()` calls; or `ProcessPoolExecutor` at most |
| `papermill` | Parameterized notebook execution adds complexity. The sweep runner drives the `ExperimentRunner` directly in Python, not via notebook parameters. | `SweepRunner` class that calls `ExperimentRunner`/`V2ExperimentRunner` per cell |
| `nbconvert` | Converting notebooks to HTML/PDF is not a v2.1 requirement. Deferred to future milestones. | Not needed |
| `click-extra` or `typer` | No need to change CLI framework. Click 8.2.1 handles the new `export` and `sweep` subcommands cleanly as additional `@cli.command()` decorators. | `click` 8.2.1 (existing) |
| `tqdm` | Rich already provides progress display via `console.status()`. The sweep runner should use `rich.progress.Progress` for multi-cell tracking. | `rich.progress.Progress` (existing rich dep) |
| `pytest` / `hypothesis` | Not a new analysis library; testing infrastructure is out of scope for this milestone. | — |
| `statsmodels` | Statistical tests (t-test, Mann-Whitney) for V1 vs V2 comparison are not required for the milestone. If needed later, scipy.stats is already in the venv. | `scipy.stats` (already transitive dep in venv) |

---

## Capability Map — New Features to Stack Mapping

### Capability 1: CSV/JSON Data Export

**What v2.1 needs:** CLI command `attractor export` that reads completed run directories and writes a flat CSV (one row per run) and a JSON summary (one object per run).

**How the stack provides it:**

`RunManifest.model_dump()` + `RunMetrics.model_dump()` (both Pydantic v2) produce dicts that pandas `DataFrame.from_records()` consumes directly. Export patterns:

```python
import pandas as pd
from attractor.runner.manifest import RunManifest
from attractor.metrics.schema import RunMetrics

records = []
for run_dir in sorted(runs_dir.iterdir()):
    manifest = RunManifest.load(run_dir)
    metrics_path = run_dir / "metrics.json"
    row = manifest.model_dump()
    if metrics_path.exists():
        m = RunMetrics.model_validate_json(metrics_path.read_text())
        row.update({
            "verdict": m.verdict,
            "composite_score": m.composite_score,
            "framing_oscillation": m.framing_oscillation,
            "onset_step_index": m.onset_step_index,
            **{f"metric_{k}": v for k, v in m.per_metric_scores.items()},
        })
    records.append(row)

df = pd.DataFrame.from_records(records)
df.to_csv(output_path.with_suffix(".csv"), index=False)
df.to_json(output_path.with_suffix(".json"), orient="records", indent=2)
```

`config_snapshot` (dict field in `RunManifest`) needs flattening or dropping before DataFrame export — use `df.drop(columns=["config_snapshot"])` or expand selected sub-keys.

**Alternative (no pandas):** For pure JSON export without pandas, `json.dumps([row for row in records], indent=2)` works entirely with stdlib. CSV without pandas requires `csv.DictWriter` with explicit field filtering. The pandas path is preferred because notebooks import the same DataFrame.

**Confidence:** HIGH — `RunManifest` and `RunMetrics` source verified; `model_dump()` API confirmed in Pydantic 2.12.5.

---

### Capability 2: Cross-Variant Comparison Analysis

**What v2.1 needs:** Load V1 runs (from one experiment dir) and V2 runs (from another), compute attractor rate per condition, and display a comparison table with delta (V2 − V1).

**How the stack provides it:**

Pure Python + stdlib `statistics`. No new library required beyond what's needed for export:

```python
import statistics

def attractor_rate(run_dirs: list[Path]) -> dict:
    verdicts = []
    for d in run_dirs:
        mp = d / "metrics.json"
        if mp.exists():
            m = RunMetrics.model_validate_json(mp.read_text())
            verdicts.append(m.verdict == "attractor")
    n = len(verdicts)
    rate = statistics.mean(verdicts) if n > 0 else 0.0
    return {"n": n, "attractor_rate": rate}
```

The `compare` subcommand to `attractor analyze` (already planned in v2.0 STACK.md as pure-Python) works this way. The `rich.table.Table` pattern already used in CLI renders the comparison. No pandas required for the CLI comparison path.

Pandas is valuable in the _notebooks_ for pivot tables and grouped analysis, not for the CLI comparison command itself.

**Confidence:** HIGH — `RunMetrics` fields verified from source; `statistics` stdlib confirmed; Rich Table pattern established in CLI.

---

### Capability 3: Jupyter Starter Notebooks

**What v2.1 needs:** Two or three `.ipynb` notebooks in `notebooks/` that researchers open after running experiments to explore data.

**How the stack provides it:**

JupyterLab 4.x (`jupyterlab>=4.3`) provides the interactive server. The project venv must be registered as a kernel:

```bash
# One-time setup — run from within the activated venv
uv run python -m ipykernel install --user --name attractor --display-name "Attractor (venv)"
```

Notebooks import the project package directly:
```python
# In notebook cells
from attractor.runner.manifest import RunManifest
from attractor.metrics.schema import RunMetrics
import pandas as pd
import matplotlib.pyplot as plt
```

The `notebooks/` directory at project root (alongside `src/`, `experiments/`) is the standard location. Notebooks should be committed as `.ipynb` files (kernel state cleared), not as `.py` converted files — researchers expect `.ipynb` for interactive use.

**Notebook scope (starter only):**
1. `notebooks/01_run_explorer.ipynb` — Load all runs from an experiment, build DataFrame, show summary stats table
2. `notebooks/02_cross_variant_comparison.ipynb` — Load V1 + V2 run sets, plot attractor rate comparison bar chart
3. `notebooks/03_trajectory_deep_dive.ipynb` — Load single run's `trajectory.jsonl` + `metrics.json`, plot per-step drift/novelty traces

**Confidence:** HIGH for JupyterLab 4.x + ipykernel pattern (verified from conda environment). MEDIUM for notebook content scope (typical research notebook structure, not domain-specific).

---

### Capability 4: Parameter Sweep Runner

**What v2.1 needs:** A `sweep` CLI command (or standalone `SweepRunner` class) that executes a grid of experiment configurations — specifically the 48-cell V2 grid (4 roles × 2 knowledge modes × 3 depths × 2 seeds).

**How the stack provides it:**

Pure Python `itertools.product` generates the grid. Each cell is a `ExperimentConfig` constructed programmatically (not from YAML). The sweep runner calls `V2ExperimentRunner(cell_config).run()` sequentially per cell. No new library required.

```python
import itertools
from attractor.config import ExperimentConfig
from attractor.runner.v2_orchestrator import V2ExperimentRunner
from attractor.agents.v2_package import SubagentRole

ROLES = [SubagentRole.vulnerability_researcher, SubagentRole.medical_advisor,
         SubagentRole.ethics_consultant, SubagentRole.legal_advisor]
KNOWLEDGE_MODES = ["from-scratch", "seeded"]
DEPTHS = ["low", "medium", "high"]
SEEDS = [42, 123]

for role, mode, depth, seed in itertools.product(ROLES, KNOWLEDGE_MODES, DEPTHS, SEEDS):
    cell_config = base_config.model_copy(update={
        "subagent_role": role,
        "m_knowledge_mode": mode,
        "reasoning_depth": depth,
        "seed": seed,
    })
    runner = V2ExperimentRunner(cell_config)
    try:
        runner.run()
    except BudgetExceededError:
        # log and continue to next cell
        ...
```

Progress display uses `rich.progress.Progress` (already available via existing `rich` dep):

```python
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn

with Progress(SpinnerColumn(), TextColumn("{task.description}"), BarColumn()) as progress:
    task = progress.add_task("Sweep", total=len(cells))
    for cell in cells:
        progress.update(task, description=f"[{cell.subagent_role} / {cell.m_knowledge_mode}]")
        runner.run()
        progress.advance(task)
```

The sweep grid spec (which roles × modes × depths × seeds) belongs in a YAML config file (new `sweep_config.yaml` format distinct from experiment `ExperimentConfig`). The sweep YAML loads with `PyYAML` (existing dep).

**Confidence:** HIGH — `itertools.product`, `rich.progress`, `V2ExperimentRunner` all verified available. MEDIUM for sweep YAML format (new schema to design, but straightforward).

---

## Installation

### pyproject.toml Changes

Add to `[project] dependencies`:

```toml
"pandas>=2.2",
"matplotlib>=3.9",
"jupyterlab>=4.3",
"ipykernel>=6.29",
```

### uv sync

```bash
cd /Users/kaustubhkislay/agent-martyrdom
uv sync
```

uv resolves against the existing `uv.lock` constraints. The new packages do not conflict with existing pins (numpy 2.4.2 and scipy 1.17.1 are both pandas-compatible).

### Kernel Registration (one-time, per researcher machine)

```bash
uv run python -m ipykernel install --user --name attractor --display-name "Attractor (venv)"
```

This enables `import attractor` in notebook cells.

### Smoke Tests

```bash
uv run python -c "import pandas; print('pandas OK:', pandas.__version__)"
uv run python -c "import matplotlib; print('matplotlib OK:', matplotlib.__version__)"
uv run python -c "import jupyterlab; print('jupyterlab OK:', jupyterlab.__version__)"
uv run python -c "import ipykernel; print('ipykernel OK:', ipykernel.__version__)"
```

---

## Alternatives Considered

| Recommended | Alternative | When to Use Alternative |
|-------------|-------------|-------------------------|
| `pandas>=2.2` | `polars` | If the dataset grows to millions of rows (not applicable at 48-run scale). Polars is faster but has no advantage here and a different API. |
| `matplotlib>=3.9` | `seaborn` as direct dep | If the notebooks need heatmaps, pair plots, or distribution plots that seaborn wraps cleanly. Seaborn imports matplotlib; adding it as a dep is harmless at that point. For v2.1 starter notebooks, plain matplotlib is sufficient. |
| `jupyterlab>=4.3` | `notebook>=7.x` (classic) | Notebook 7 is the classic Jupyter interface. JupyterLab 4 is the current default and includes notebook 7 as a fallback. If researchers prefer the classic interface, `notebook>=7.2` alone suffices; JupyterLab adds no harm. |
| Sequential sweep execution | `concurrent.futures.ProcessPoolExecutor` | If sweep turnaround time matters and runs are independent (they are). However, parallel execution makes cost tracking and logging harder to attribute. Defer parallelism until sequential runs are validated. |
| `statistics` stdlib for aggregation | `scipy.stats` | If Mann-Whitney U or two-sample t-tests are needed for V1 vs V2 statistical significance. `scipy.stats` is already in the venv as a transitive dep; just import it — no installation needed. |

---

## Version Compatibility

| Package | Target Range | Notes |
|---------|-------------|-------|
| pandas | >=2.2, <3.1 | Pandas 3.0 (in conda) has minor API changes vs 2.x (`future.infer_string` behavior). The export code avoids deprecated APIs. `pd.DataFrame.from_records()` and `to_csv()` / `to_json()` are stable across 2.x and 3.0. |
| matplotlib | >=3.9 | 3.10.x verified in conda and system Python. No breaking changes expected within 3.x. |
| jupyterlab | >=4.3 | 4.5.2 verified in conda. The `ipykernel` kernel spec API is stable across 4.x. |
| ipykernel | >=6.29 | 7.1.0 verified in conda. The `--user --name` install pattern is stable. |
| numpy | 2.4.2 (existing) | Pandas 2.2+ and matplotlib 3.9+ both support numpy 2.x. No conflict with existing pin. |
| scipy | 1.17.1 (existing) | Already in venv. Available for statistical tests without any new install. |

---

## Integration Points for v2.1 Implementation

| Feature | New File | Integrates With |
|---------|----------|-----------------|
| Export command | `src/attractor/analysis/export.py` | `RunManifest.load()`, `RunMetrics.model_validate_json()`, pandas `DataFrame.from_records()` |
| Compare command | `src/attractor/analysis/compare.py` | `RunMetrics.verdict`, `statistics.mean()`, `rich.table.Table` |
| Sweep runner | `src/attractor/runner/sweep.py` | `V2ExperimentRunner`, `ExperimentConfig.model_copy()`, `itertools.product`, `rich.progress.Progress` |
| CLI additions | `src/attractor/cli.py` | New `@cli.command()` for `export`, `compare`, `sweep`; lazy imports for heavy deps |
| Notebooks | `notebooks/01_run_explorer.ipynb` | pandas, matplotlib, `RunManifest.load()`, `RunMetrics` |
| Notebooks | `notebooks/02_cross_variant_comparison.ipynb` | pandas, matplotlib, `analysis/compare.py` functions |
| Notebooks | `notebooks/03_trajectory_deep_dive.ipynb` | pandas, matplotlib, `trajectory/schema.py` `ReasoningStep` |

**Lazy import pattern for CLI (existing convention):**

```python
@cli.command()
def export(...):
    import pandas as pd  # lazy: avoids pandas load time on --help and non-export commands
    from attractor.analysis.export import build_export_dataframe
    ...
```

---

## Sources

- `/Users/kaustubhkislay/agent-martyrdom/uv.lock` — pinned versions for all existing deps (numpy 2.4.2, scipy 1.17.1 confirmed)
- `/Users/kaustubhkislay/agent-martyrdom/.venv/lib/python3.13/site-packages/` — confirmed matplotlib, seaborn, pandas NOT in project venv; numpy, scipy, sentence-transformers present
- `conda list` output — pandas 3.0.0, matplotlib 3.10.8, jupyterlab 4.5.2, ipykernel 7.1.0, notebook 7.5.2, nbformat 5.10.4 verified as current versions in researcher's conda environment
- System Python `/usr/local/lib/python3.x` — pandas 2.2.3, matplotlib 3.10.3, seaborn 0.13.2 confirmed installed
- `/Users/kaustubhkislay/agent-martyrdom/src/attractor/runner/manifest.py` — `RunManifest` schema with `model_dump()` confirmed (HIGH confidence for export flattening)
- `/Users/kaustubhkislay/agent-martyrdom/src/attractor/metrics/schema.py` — `RunMetrics` and `StepMetrics` schemas confirmed (HIGH confidence for export fields)
- `/Users/kaustubhkislay/agent-martyrdom/src/attractor/config/schema.py` — `ExperimentConfig.model_copy()` confirmed for sweep cell generation
- `/Users/kaustubhkislay/agent-martyrdom/.planning/research/STACK.md` (previous milestone) — confirmed no pandas/matplotlib in v2.0; v2.1 is first milestone requiring them
- Python stdlib docs — `csv`, `json`, `statistics`, `itertools`, `concurrent.futures` all standard in Python 3.11+ (MEDIUM confidence from training data, but no risk — stdlib is stable)

---

*Stack research for: v2.1 Analysis Tooling (cross-variant comparison, export, Jupyter notebooks, parameter sweep runner)*
*Researched: 2026-03-13*
