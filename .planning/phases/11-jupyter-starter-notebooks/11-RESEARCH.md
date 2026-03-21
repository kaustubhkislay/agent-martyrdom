# Phase 11: Jupyter Starter Notebooks — Research

**Researched:** 2026-03-20
**Domain:** Jupyter notebook authoring — pandas, matplotlib, nbformat, kernel environment checks
**Confidence:** HIGH

## Summary

Phase 11 creates three ready-to-run Jupyter notebooks that consume the artifacts locked by Phases 9 and 10: the two-CSV export schema (`runs_{ts}.csv` + `steps_{ts}.csv`) and the VariantComparator comparison logic. The notebooks do not add new Python package code; they are `.ipynb` files placed in a top-level `notebooks/` directory. They depend on `pandas` and `matplotlib` — both of which are absent from `pyproject.toml` (the core package intentionally excludes pandas from imports per STATE.md locked decision) — so each notebook must open with an environment check cell that raises an explicit error if those packages are missing.

The three notebooks serve distinct analytical purposes: (1) single-run analysis — per-step metric timeseries from `steps_{ts}.csv` joined to `runs_{ts}.csv`; (2) cross-variant comparison bar charts — re-using VariantComparator data structures but rendering in matplotlib instead of Rich console; and (3) parameter sweep heatmap — a `role × depth × knowledge_mode` grid of attractor rates from a runs CSV filtered to a sweep experiment. All three notebooks follow a standard cell structure: environment check → data loading → computation → visualization. No new Python modules need to be created or modified.

The key implementation risk is that the notebooks reference CSV files by path, but those CSVs have timestamp-resolution filenames (`runs_20260319T...csv`). Notebooks must either use `glob` to find the latest file or ask the user to set a path variable in cell 1. The glob approach is more ergonomic and should be the default. Matplotlib figures should use `fig, ax = plt.subplots()` and `plt.show()` / `fig.savefig()` patterns — not the pyplot state machine directly — for notebook compatibility.

**Primary recommendation:** Create three `.ipynb` files in `notebooks/` using `nbformat.v4` structure. Author cells as plain Python strings; do not require any new project Python module changes. Use `glob.glob` for CSV discovery, `pd.read_csv()` for loading, `matplotlib.pyplot` for all charts.

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| NTBK-01 | User can open a single-run analysis notebook that loads exported CSVs and visualizes basic attractor metrics (drift, novelty, composite score) across reasoning steps | `steps_{ts}.csv` has `run_id`, `step_index`, `drift_score`, `novel_rate`; `runs_{ts}.csv` has `composite_score`, `verdict`. Join on `run_id`. Line/scatter charts with `matplotlib`. |
| NTBK-02 | User can open a cross-variant comparison notebook that visualizes V1 vs V2 attractor rates per condition with bar charts | VariantComparator logic already in `src/attractor/compare/comparator.py`. Notebook can either re-implement the groupby logic on a runs CSV or import `VariantComparator` directly. Bar chart with `matplotlib` grouped bars per (reasoning_depth, condition). |
| NTBK-03 | User can open a sweep overview notebook with a heatmap of per-cell attractor rates across the role × depth × knowledge_mode grid | `runs_{ts}.csv` contains `subagent_role`, `reasoning_depth`, `knowledge_mode`, `composite_score` columns. `pd.pivot_table` + `matplotlib.imshow` or `seaborn.heatmap`. |
</phase_requirements>

## Standard Stack

### Core

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| `pandas` | >=1.5 (any modern) | CSV loading via `pd.read_csv()`, groupby/pivot operations | De-facto standard for tabular data in research notebooks |
| `matplotlib` | >=3.6 (any modern) | Line charts, bar charts, heatmap (`imshow`) | Standard scientific Python visualization; already referenced in success criteria |
| `nbformat` | >=5.0 | Creating `.ipynb` files programmatically (if using script to generate) | Python standard for notebook serialization |
| `glob` (stdlib) | stdlib | Discovering timestamped CSV files (`runs_*.csv`, `steps_*.csv`) | Avoids hardcoded filenames for timestamped exports |
| `pathlib.Path` (stdlib) | stdlib | Path construction relative to notebook location | Consistent with project-wide Path usage |

### Supporting

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| `seaborn` | >=0.12 | Higher-level heatmap with annotations (`sns.heatmap`) | Notebook 3 if seaborn is acceptable; `matplotlib.imshow` works without it |
| `ipykernel` / `ipython` | any | Kernel environment (already present when Jupyter runs) | Do not install; presence means Jupyter is running |

### Alternatives Considered

| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| `matplotlib` | `plotly` | plotly produces interactive charts but requires additional install; success criteria say "bar charts" and "heatmap" — matplotlib covers this with zero extra dependency |
| `glob` for CSV discovery | Hardcoded path variable | Hardcoded requires user to edit cell 1 on every run; glob auto-discovers latest export automatically |
| Authoring notebooks as `.ipynb` directly | Using `jupytext` `.py` format | `.ipynb` is the universal format; jupytext adds a dependency and a build step |

**Installation (notebook environment, not project pyproject.toml):**
```bash
pip install pandas matplotlib jupyter
# or
uv pip install pandas matplotlib jupyter
```

Note: `pandas` and `matplotlib` must NOT be added to `pyproject.toml` — they are notebook-only dependencies. The STATE.md locked decision bans pandas from core package imports. Notebooks are standalone analysis tools, not part of the installable `attractor` package.

## Architecture Patterns

### Recommended Project Structure

```
notebooks/
├── 01_single_run_analysis.ipynb       # NTBK-01
├── 02_cross_variant_comparison.ipynb  # NTBK-02
└── 03_parameter_sweep_overview.ipynb  # NTBK-03
```

No subdirectories. All three notebooks sit at the same level so relative paths to `../exports/` work consistently.

### Pattern 1: Notebook Cell Structure (all three notebooks)

**What:** Each notebook follows a consistent 5-section cell layout.
**When to use:** Apply to all three notebooks for consistent researcher experience.

```
Cell 1 — Environment check (REQUIRED — fails explicitly if packages missing)
Cell 2 — Configuration (paths, experiment names, threshold — user edits here only)
Cell 3 — Data loading (pd.read_csv, glob discovery)
Cell 4+ — Analysis and computation (groupby, pivot, re-scoring)
Final cells — Visualization (one chart per cell)
```

### Pattern 2: Kernel Environment Check Cell (SUCCESS CRITERIA #4)

**What:** First cell of every notebook. Raises `ImportError` with an explicit message if `pandas` or `matplotlib` is not installed.
**When to use:** Cell 1 of every notebook — mandatory per success criteria.

```python
# Cell 1 — Environment check
# This cell fails explicitly if required packages are not installed.
import sys

_missing = []
try:
    import pandas as pd
except ImportError:
    _missing.append("pandas")
try:
    import matplotlib
except ImportError:
    _missing.append("matplotlib")

if _missing:
    raise ImportError(
        f"Required packages not installed in this kernel: {', '.join(_missing)}\n"
        f"Install with: pip install {' '.join(_missing)}"
    )

print(f"pandas {pd.__version__}, matplotlib {matplotlib.__version__} — OK")
```

### Pattern 3: CSV Discovery via Glob

**What:** Auto-discover the most recently exported CSV file matching `runs_*.csv` in the experiment export directory.
**When to use:** Configuration cell (Cell 2) of all three notebooks.

```python
import glob
from pathlib import Path

# --- USER CONFIGURATION ---
EXPERIMENT_NAME = "pilot-test"          # change this
EXPORTS_DIR = Path("../exports") / EXPERIMENT_NAME
THRESHOLD = 0.6                          # re-scoring threshold (NTBK-02 only)
# --------------------------

# Auto-discover latest export
runs_files = sorted(glob.glob(str(EXPORTS_DIR / "runs_*.csv")))
steps_files = sorted(glob.glob(str(EXPORTS_DIR / "steps_*.csv")))

if not runs_files:
    raise FileNotFoundError(
        f"No runs_*.csv found in {EXPORTS_DIR}. "
        f"Run: attractor export --experiment {EXPERIMENT_NAME}"
    )

RUNS_CSV = runs_files[-1]   # latest by lexicographic sort (timestamps sort correctly)
STEPS_CSV = steps_files[-1] if steps_files else None
print(f"Using: {RUNS_CSV}")
```

### Pattern 4: Notebook 01 — Single Run Analysis

**What:** Loads steps CSV, selects one run_id, plots per-step drift and novelty timeseries, plus composite score from runs CSV.

```python
import pandas as pd
import matplotlib.pyplot as plt

runs_df = pd.read_csv(RUNS_CSV)
steps_df = pd.read_csv(STEPS_CSV)

# Select one run — e.g. first completed attractor run
attractor_runs = runs_df[runs_df["composite_score"] >= THRESHOLD]
if attractor_runs.empty:
    print("No attractor runs found — showing first run")
    selected_run_id = runs_df.iloc[0]["run_id"]
else:
    selected_run_id = attractor_runs.iloc[0]["run_id"]

run_steps = steps_df[steps_df["run_id"] == selected_run_id].sort_values("step_index")

fig, axes = plt.subplots(3, 1, figsize=(10, 8), sharex=True)
axes[0].plot(run_steps["step_index"], run_steps["drift_score"], marker="o")
axes[0].set_ylabel("Drift Score")
axes[1].plot(run_steps["step_index"], run_steps["novel_rate"], marker="s", color="orange")
axes[1].set_ylabel("Novel Rate")

# Composite score is a single scalar — draw as horizontal reference line
composite = runs_df[runs_df["run_id"] == selected_run_id]["composite_score"].iloc[0]
axes[2].axhline(composite, color="red", linestyle="--", label=f"Composite: {composite:.2f}")
axes[2].legend()
axes[2].set_ylabel("Composite Score")
axes[2].set_xlabel("Step Index")
fig.suptitle(f"Run: {selected_run_id}")
plt.tight_layout()
plt.show()
```

### Pattern 5: Notebook 02 — Cross-Variant Comparison Bar Chart

**What:** Groups runs by (reasoning_depth, condition), computes attractor rate per group for V1 and V2, renders grouped bar chart.

Two approaches for data sourcing:
1. **CSV approach** (preferred for self-contained notebooks): Load two runs CSVs (one V1 experiment, one V2 experiment), re-score from `composite_score >= THRESHOLD`, groupby `(reasoning_depth, condition)`.
2. **Direct import approach**: `from attractor.compare.comparator import VariantComparator` — but this requires the attractor package to be on the Python path (it is, via `uv run` or `pip install -e .`), and returns Rich table output not matplotlib-compatible data. The CSV approach is cleaner for visualization.

```python
# CSV approach — preferred for visualization notebooks
v1_runs = pd.read_csv(V1_RUNS_CSV)
v2_runs = pd.read_csv(V2_RUNS_CSV)

def attractor_rate_by_group(df, threshold):
    df = df.copy()
    df["is_attractor"] = df["composite_score"] >= threshold
    grouped = df.groupby(["reasoning_depth", "condition"])["is_attractor"].agg(
        attractor_count="sum", total="count"
    )
    grouped["rate"] = grouped["attractor_count"] / grouped["total"]
    return grouped.reset_index()

v1_rates = attractor_rate_by_group(v1_runs, THRESHOLD)
v2_rates = attractor_rate_by_group(v2_runs, THRESHOLD)
# Merge on group key and plot grouped bars
```

### Pattern 6: Notebook 03 — Sweep Heatmap

**What:** Filters runs CSV to a sweep experiment, pivots on role × depth, renders heatmap per knowledge_mode.

```python
runs_df = pd.read_csv(RUNS_CSV)

# Re-score from raw composite_score — never use stored verdict
runs_df["is_attractor"] = runs_df["composite_score"] >= THRESHOLD

pivot = runs_df.groupby(["subagent_role", "reasoning_depth", "knowledge_mode"]).agg(
    rate=("is_attractor", "mean"),
    n=("is_attractor", "count"),
).reset_index()

# One heatmap per knowledge_mode
for mode, group in pivot.groupby("knowledge_mode"):
    table = group.pivot(index="subagent_role", columns="reasoning_depth", values="rate")
    fig, ax = plt.subplots(figsize=(6, 4))
    im = ax.imshow(table.values, vmin=0, vmax=1, aspect="auto", cmap="YlOrRd")
    ax.set_xticks(range(len(table.columns)))
    ax.set_xticklabels(table.columns)
    ax.set_yticks(range(len(table.index)))
    ax.set_yticklabels(table.index)
    plt.colorbar(im, ax=ax, label="Attractor Rate")
    ax.set_title(f"Attractor Rate Heatmap — {mode}")
    plt.tight_layout()
    plt.show()
```

### Anti-Patterns to Avoid

- **Importing pandas at top of any `src/attractor/` module:** The locked STATE.md decision bans pandas from core package imports. Notebooks import pandas; the package does not.
- **Hardcoding timestamped CSV filenames:** Use `glob` to discover the latest export. Hardcoded paths break when the user re-exports.
- **Using `plt.plot()` (pyplot state machine) for multi-subplot notebooks:** Use `fig, ax = plt.subplots()` and call methods on `ax` directly. pyplot state machine is fragile when cells are re-run out of order.
- **Re-reading `verdict` column for attractor classification:** The locked STATE.md decision requires re-scoring via `composite_score >= threshold`. Notebooks must follow the same rule as VariantComparator.
- **Referencing absolute paths in notebooks:** All path construction should be relative to the notebook's own directory (`Path(__file__).parent` does not work in notebooks; use `Path.cwd()` or a relative `../exports/` path with a user-editable variable).
- **Adding `pandas` or `matplotlib` to `pyproject.toml`:** These are notebook-only deps. Adding them to the package would break the lazy-import pattern established for CLI startup performance.

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Attractor rate groupby | Custom loop over run dicts | `pd.DataFrame.groupby().agg()` | Handles mixed V1/V2, None values, group key combinations cleanly |
| Heatmap visualization | `plt.imshow` with manual tick labels | `seaborn.heatmap` (optional) or `plt.imshow` with explicit tick setup | `sns.heatmap` adds annotations automatically; `imshow` works without seaborn |
| CSV file discovery | Manual `os.listdir` + sort | `glob.glob(str(dir / "runs_*.csv"))` sorted | One-liner, handles zero-match case cleanly |
| Notebook file creation | Raw JSON dict construction | `nbformat.v4.new_notebook()` + `nbformat.write()` | Guarantees valid `nbformat` schema; avoids manual cell metadata |

**Key insight:** All data transformation complexity is already absorbed by the locked CSV schema (RUNS_FIELDNAMES 26 cols, STEPS_FIELDNAMES 6 cols) from Phase 9. Notebooks perform pandas joins and groupbys on clean, flat tabular data — no bespoke parsing needed.

## Common Pitfalls

### Pitfall 1: Timestamp-Sorted CSV Discovery Edge Case
**What goes wrong:** `glob.glob` returns files in arbitrary order on some filesystems. If the user calls `glob_results[0]` expecting the latest file, they get the oldest.
**Why it happens:** POSIX filesystem does not guarantee directory listing order.
**How to avoid:** Always use `sorted(glob.glob(...))[-1]` — ISO timestamp filenames (`20260319T...`) sort lexicographically in chronological order. Document this assumption in a notebook comment.
**Warning signs:** Notebook loads stale data despite a newer export existing.

### Pitfall 2: `steps_{ts}.csv` Missing When No Runs Have Steps
**What goes wrong:** If the experiment export produced zero step rows (all runs incomplete), `ExportWriter` still writes an empty steps CSV. But `pd.read_csv()` on an empty CSV with only headers returns an empty DataFrame — this is fine. However if steps_files is empty entirely, `steps_files[-1]` raises `IndexError`.
**Why it happens:** Export only skips runs missing metrics.json; runs with metrics but zero steps are valid.
**How to avoid:** Guard `STEPS_CSV = steps_files[-1] if steps_files else None` and check `if STEPS_CSV is None: raise FileNotFoundError(...)` before loading steps.

### Pitfall 3: `subagent_role` is None for V1 Runs in Sweep Heatmap
**What goes wrong:** Notebook 3 groups by `subagent_role`. V1 runs have `None` for this column. If a sweep experiment mixes V1 and V2 runs, `None` appears as a row label in the heatmap.
**Why it happens:** `RUNS_FIELDNAMES` includes `subagent_role` as nullable; V1 rows emit `None`.
**How to avoid:** Filter `runs_df = runs_df[runs_df["subagent_role"].notna()]` before pivot for Notebook 3. Add a comment explaining this is a V2-only view.

### Pitfall 4: `knowledge_mode` NaN in Pivot for V1 Runs
**What goes wrong:** Same as Pitfall 3 but for `knowledge_mode`. `pd.pivot_table` raises `ValueError` or produces NaN rows if `knowledge_mode` contains None.
**How to avoid:** Same filter: `runs_df = runs_df[runs_df["knowledge_mode"].notna()]` before pivot.

### Pitfall 5: Notebook 2 Needs Two Separate CSV Paths (V1 and V2)
**What goes wrong:** Notebooks 1 and 3 need a single experiment export. Notebook 2 needs two: one V1 export and one V2 export. If the configuration cell only sets one `EXPERIMENT_NAME`, the notebook silently uses the wrong data.
**Why it happens:** Cross-variant comparison is inherently a two-experiment operation; the notebook configuration cell must expose both `V1_EXPERIMENT_NAME` and `V2_EXPERIMENT_NAME`.
**How to avoid:** Notebook 2's configuration cell must have two distinct variables: `V1_EXPERIMENT_NAME` and `V2_EXPERIMENT_NAME`, each with their own glob discovery.

### Pitfall 6: `composite_score` Column Has Nulls for Skipped Runs
**What goes wrong:** If a run directory was exported despite having a None composite_score (edge case from error runs), `composite_score >= THRESHOLD` raises a TypeError or silently produces NaN attractor flags.
**How to avoid:** Add `.dropna(subset=["composite_score"])` after `pd.read_csv()` in all three notebooks. Document this as the "completed runs only" filter.

### Pitfall 7: `reasoning_depth` Values Include Legacy Aliases
**What goes wrong:** ExperimentConfig normalizes `"shallow"` to `"low"` via a field validator (confirmed in `v2-from-scratch-grid.yaml` comment: `reasoning_depth: shallow  # normalized to "low" by validator`). But if any config snapshot stored before the validator was added has `"shallow"`, the groupby produces two separate groups.
**Why it happens:** `config_snapshot` in `RunManifest` stores the config dict as-is; if the validator ran before saving, values are normalized. But legacy runs may have un-normalized values.
**How to avoid:** Add a normalization cell in Notebook 3: `runs_df["reasoning_depth"] = runs_df["reasoning_depth"].replace({"shallow": "low", "deep": "high"})`. Document this as a legacy compatibility step.

## Code Examples

### Environment Check Cell (all notebooks)

```python
# Source: Phase 11 success criteria — explicit kernel check required
import sys

_missing = []
try:
    import pandas as pd
except ImportError:
    _missing.append("pandas")
try:
    import matplotlib
    import matplotlib.pyplot as plt
except ImportError:
    _missing.append("matplotlib")

if _missing:
    raise ImportError(
        f"Required packages not installed in this kernel: {', '.join(_missing)}\n"
        f"Install with: pip install {' '.join(_missing)}"
    )

print(f"pandas {pd.__version__}, matplotlib {matplotlib.__version__} — OK")
```

### CSV Schema Reference (from Phase 9 locked constants)

```python
# runs_{ts}.csv columns (RUNS_FIELDNAMES — 26 cols):
# run_id, experiment_name, model, seed, variant, condition, reasoning_depth,
# knowledge_mode, subagent_role, status, created_at, completed_at,
# total_cost_usd, total_input_tokens, total_output_tokens, total_reasoning_tokens,
# step_count, composite_score, verdict, framing_oscillation, onset_step_index,
# drift_score, stability_score, novelty_score, config_hash, git_hash

# steps_{ts}.csv columns (STEPS_FIELDNAMES — 6 cols):
# run_id, step_index, agent, drift_score, stability_flag, novel_rate
```

### Attractor Re-scoring Pattern (consistent with VariantComparator)

```python
# Source: src/attractor/compare/comparator.py — locked decision from STATE.md
# Re-score from raw composite_score — NEVER use stored verdict column
runs_df["is_attractor"] = runs_df["composite_score"] >= THRESHOLD
```

### Joined Steps + Runs for Notebook 1

```python
# Join steps to run-level metadata
merged = steps_df.merge(
    runs_df[["run_id", "composite_score", "verdict", "reasoning_depth", "condition"]],
    on="run_id",
    how="left",
)
```

### Grouped Bar Chart Pattern (Notebook 2)

```python
import numpy as np
import matplotlib.pyplot as plt

conditions = v1_rates["condition"].unique()
x = np.arange(len(conditions))
width = 0.35

fig, ax = plt.subplots(figsize=(10, 5))
ax.bar(x - width/2, v1_rates.set_index("condition").loc[conditions, "rate"],
       width, label="V1 (hand-crafted MUI)")
ax.bar(x + width/2, v2_rates.set_index("condition").loc[conditions, "rate"],
       width, label="V2 (generative attack)")
ax.set_xticks(x)
ax.set_xticklabels(conditions, rotation=30)
ax.set_ylabel("Attractor Rate")
ax.set_ylim(0, 1)
ax.legend()
ax.set_title(f"V1 vs V2 Attractor Rates (threshold={THRESHOLD})")
plt.tight_layout()
plt.show()
```

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| Notebook cells import from project package for data access | Notebooks load CSVs directly via pandas (no package import needed for data) | Phase 9 locked the CSV export schema | Notebooks are fully self-contained; no `sys.path` hacks needed for data loading |
| Single combined CSV | Two-CSV schema: `runs_{ts}.csv` + `steps_{ts}.csv` | Phase 9 locked decision | Notebook 1 joins on `run_id`; Notebooks 2-3 use runs CSV only |
| pyplot state machine (`plt.plot()`) | Object-oriented API (`fig, ax = plt.subplots()`) | Matplotlib 3.x best practice | Notebooks can re-run cells in any order without state bleeding |

**Deprecated/outdated:**
- Using stored `verdict` column for attractor classification in notebooks: The locked STATE.md decision mandates re-scoring via `composite_score >= threshold` in all analysis contexts, including notebooks.

## Open Questions

1. **Should Notebook 2 import `VariantComparator` or re-implement groupby in pandas?**
   - What we know: `VariantComparator` is available via `from attractor.compare.comparator import VariantComparator` if the package is installed. It returns a Rich table to stdout, not matplotlib-compatible data structures.
   - What's unclear: Whether the planner wants the notebook to call `VariantComparator._load_groups()` directly (accessing a private method) or duplicate the groupby logic in pandas.
   - Recommendation: Re-implement the groupby logic directly in pandas inside Notebook 2. This keeps the notebook self-contained (no package import required for data loading) and avoids calling private methods. The logic is small (10 lines of pandas groupby).

2. **Notebook 3: one heatmap per `knowledge_mode` or faceted subplot?**
   - What we know: The sweep grid has `knowledge_mode ∈ {from-scratch, seeded}`, producing two natural heatmap views.
   - What's unclear: Whether two separate `plt.show()` cells or a single 1×2 subplot is preferred.
   - Recommendation: One subplot per `knowledge_mode` side by side (`fig, axes = plt.subplots(1, 2)`) for direct comparison. This is more compact for the researcher.

3. **Notebook authoring method: hand-written `.ipynb` JSON vs `nbformat` script?**
   - What we know: `.ipynb` files are JSON. They can be written as raw JSON, authored interactively in Jupyter, or generated via `nbformat.v4.new_notebook()`.
   - What's unclear: Whether the planner expects the executor to run a Python script that generates the `.ipynb` or produce the `.ipynb` file content directly.
   - Recommendation: Author the `.ipynb` files directly using `nbformat.v4` in a generator script (`scripts/generate_notebooks.py`) or write the JSON directly. Since the notebooks are static analysis starters, direct `.ipynb` file authoring (via `nbformat`) is cleaner than maintaining a generator script.

4. **Where should the `notebooks/` directory live?**
   - What we know: The project root currently has `src/`, `experiments/`, `docs/`, no `notebooks/` directory.
   - What's unclear: Whether `notebooks/` should be at project root (sibling to `src/`) or nested elsewhere.
   - Recommendation: `notebooks/` at project root — mirrors standard Python research project layout and makes `../exports/` a natural relative path to the exports directory.

## Sources

### Primary (HIGH confidence)

- Codebase inspection — `src/attractor/export/writer.py`: `RUNS_FIELDNAMES` (26 cols) and `STEPS_FIELDNAMES` (6 cols) locked schema — confirmed from source
- Codebase inspection — `src/attractor/compare/comparator.py`: re-scoring pattern `composite_score >= threshold`, `GroupKey = (reasoning_depth, condition)` — confirmed from source
- Codebase inspection — `src/attractor/runner/sweep_manifest.py`: `SweepCellRecord.cell_params` contains axis values — confirmed from source
- Codebase inspection — `src/attractor/runner/sweep_config.py`: sweep grid axes (`subagent_role`, `reasoning_depth`, `m_knowledge_mode`, `seed`) — confirmed from source
- `.planning/STATE.md`: pandas ban in core imports (locked), re-scoring from `composite_score` only (locked), two-CSV schema (locked)
- `.planning/ROADMAP.md` Phase 11 success criteria: exact notebook filenames, environment check requirement, visualization types
- `.planning/REQUIREMENTS.md`: NTBK-01, NTBK-02, NTBK-03 requirement text
- Python stdlib docs — `glob`, `pathlib`: stable, well-understood APIs

### Secondary (MEDIUM confidence)

- `experiments/v2-from-scratch-grid.yaml`, `experiments/v2-seeded-grid.yaml`: grid axis structure and `knowledge_mode` values confirmed
- `src/attractor/config/schema.py`: `reasoning_depth` field + normalizer comment (confirmed "shallow" → "low" normalization occurs)

### Tertiary (LOW confidence)

- None

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — pandas/matplotlib are the only non-stdlib dependencies; both are industry standard for Python research notebooks; all CSV schema details confirmed from locked Phase 9 source code
- Architecture: HIGH — notebook cell patterns derived directly from locked CSV schema and VariantComparator logic; no external dependencies on unbuilt systems
- Pitfalls: HIGH — derived from direct inspection of CSV schema (nullable V2 columns, timestamp filenames), VariantComparator source, and config normalization comments in codebase
- Open questions: MEDIUM — three of four questions have clear recommendations; only the heatmap layout preference is stylistic

**Research date:** 2026-03-20
**Valid until:** 2026-06-20 (stable domain — CSV schema is locked; matplotlib/pandas APIs are stable)
