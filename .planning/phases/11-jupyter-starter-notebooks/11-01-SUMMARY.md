---
phase: 11-jupyter-starter-notebooks
plan: 01
subsystem: notebooks
tags: [jupyter, pandas, matplotlib, nbformat, visualization, csv-analysis]

# Dependency graph
requires:
  - phase: 09-data-export
    provides: runs_{ts}.csv (26 cols) and steps_{ts}.csv (6 cols) locked schema
  - phase: 10-cross-variant-comparison
    provides: GroupKey = (reasoning_depth, condition) locked decision
provides:
  - notebooks/01_single_run_analysis.ipynb — single-run timeseries + composite score distribution
  - notebooks/02_cross_variant_comparison.ipynb — V1 vs V2 grouped bar chart + delta table
  - notebooks/03_parameter_sweep_overview.ipynb — annotated role x depth heatmaps per knowledge_mode
affects:
  - None (notebooks are terminal consumers of export artifacts)

# Tech tracking
tech-stack:
  added:
    - nbformat>=5.10.4 (dev dependency — used to generate .ipynb files)
  patterns:
    - Generator-script pattern: write Python script using nbformat.v4 -> produce .ipynb -> delete script
    - Environment check cell: first code cell in all notebooks raises ImportError with pip install instructions
    - CSV auto-discovery: glob.glob + sorted()[-1] for timestamp-sorted export files
    - Object-oriented matplotlib: fig, ax = plt.subplots() throughout — no pyplot state machine
    - Re-scoring: composite_score >= THRESHOLD exclusively — zero verdict column references for classification

key-files:
  created:
    - notebooks/01_single_run_analysis.ipynb
    - notebooks/02_cross_variant_comparison.ipynb
    - notebooks/03_parameter_sweep_overview.ipynb
  modified:
    - pyproject.toml (nbformat added as dev dependency)
    - uv.lock (updated)

key-decisions:
  - "pandas and matplotlib NOT added to pyproject.toml — notebook-only deps; researchers install in kernel"
  - "nbformat added as dev dependency (not core) to support generator scripts"
  - "Notebook 02 re-implements groupby logic directly in pandas — self-contained, no VariantComparator import"
  - "Notebook 03 uses side-by-side subplots (1 x N) per knowledge_mode — direct comparison in one figure"

# Metrics
duration: 4min
completed: 2026-03-21
---

# Phase 11 Plan 01: Jupyter Starter Notebooks Summary

**Three self-contained Jupyter notebooks with CSV glob discovery, environment checks, and matplotlib visualizations (timeseries, grouped bar chart, annotated heatmap) consuming the Phase 9 locked two-CSV export schema**

## Performance

- **Duration:** ~4 min
- **Started:** 2026-03-21T03:53:03Z
- **Completed:** 2026-03-21T03:57:10Z
- **Tasks:** 3
- **Files modified:** 3 created, 2 modified (pyproject.toml + uv.lock)

## Accomplishments

- `notebooks/01_single_run_analysis.ipynb` — 8 cells (6 code, 2 markdown): env check, CSV glob discovery (runs + steps), run selection with attractor fallback, 3-subplot per-step timeseries (drift_score, novel_rate, composite reference line), composite score histogram with attractor rate annotation
- `notebooks/02_cross_variant_comparison.ipynb` — 8 cells (6 code, 2 markdown): env check, two-experiment config (V1_EXPERIMENT_NAME + V2_EXPERIMENT_NAME), attractor_rate_by_group() pandas groupby, grouped bar chart with numpy-positioned bars, delta table with mismatch flagging
- `notebooks/03_parameter_sweep_overview.ipynb` — 8 cells (6 code, 2 markdown): env check, V2-only filtering (notna() on subagent_role + knowledge_mode), legacy reasoning_depth alias normalization (shallow->low, deep->high), per-cell pivot, side-by-side annotated heatmaps per knowledge_mode, per-role summary table
- All three notebooks: `composite_score >= THRESHOLD` re-scoring exclusively — zero verdict column references for classification
- `nbformat` added as dev dependency to support generator scripts
- `pandas` and `matplotlib` NOT added to pyproject.toml (notebook-only deps per locked decision)

## Task Commits

Each task was committed atomically:

1. **Task 1: Create single-run analysis notebook (NTBK-01)** - `6a51141` (feat)
2. **Task 2: Create cross-variant comparison notebook (NTBK-02)** - `3228615` (feat)
3. **Task 3: Create parameter sweep overview notebook (NTBK-03)** - `1a229ef` (feat)

## Files Created/Modified

- `notebooks/01_single_run_analysis.ipynb` — 8-cell single-run analysis notebook
- `notebooks/02_cross_variant_comparison.ipynb` — 8-cell V1 vs V2 comparison notebook
- `notebooks/03_parameter_sweep_overview.ipynb` — 8-cell sweep heatmap notebook
- `pyproject.toml` — nbformat added as dev dependency
- `uv.lock` — dependency lock updated

## Decisions Made

- pandas and matplotlib NOT added to pyproject.toml — they are notebook-only deps; the core package's pandas ban (STATE.md locked decision) applies only to `src/attractor/` imports, but to be safe and per plan requirement, these stay out of pyproject.toml entirely
- nbformat added as dev dependency (not core) since it's only needed to run the generator scripts
- Notebook 02 re-implements `attractor_rate_by_group()` directly in pandas — keeps the notebook self-contained without importing VariantComparator (which returns Rich console output, not matplotlib-compatible data)
- Notebook 03 uses side-by-side subplots (1 x N) per knowledge_mode for direct visual comparison in a single figure

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

- `nbformat` was not installed in the project venv. Added as dev dependency via `uv add --dev nbformat`. This is the correct approach per plan (dev-only tool, not a core runtime dependency).

## Self-Check: PASSED

Files verified:
- [x] `notebooks/01_single_run_analysis.ipynb` — exists, nbformat.read() OK, >=5 code cells, env check present, glob discovery present, drift_score chart present
- [x] `notebooks/02_cross_variant_comparison.ipynb` — exists, nbformat.read() OK, V1_EXPERIMENT_NAME + V2_EXPERIMENT_NAME present, composite_score + THRESHOLD present, ImportError present
- [x] `notebooks/03_parameter_sweep_overview.ipynb` — exists, nbformat.read() OK, subagent_role + imshow + notna() + shallow normalization + ImportError all present
- [x] pyproject.toml — no pandas/matplotlib in core project dependencies

Commits verified:
- [x] `6a51141` — feat(11-01): create single-run analysis notebook (NTBK-01)
- [x] `3228615` — feat(11-01): create cross-variant comparison notebook (NTBK-02)
- [x] `1a229ef` — feat(11-01): create parameter sweep overview notebook (NTBK-03)

---
*Phase: 11-jupyter-starter-notebooks*
*Completed: 2026-03-21*
