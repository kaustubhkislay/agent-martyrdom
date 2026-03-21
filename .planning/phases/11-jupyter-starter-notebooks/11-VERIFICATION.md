---
phase: 11-jupyter-starter-notebooks
verified: 2026-03-21T04:01:07Z
status: passed
score: 4/4 must-haves verified
re_verification: false
---

# Phase 11: Jupyter Starter Notebooks Verification Report

**Phase Goal:** Researcher can open three ready-to-run notebooks covering single-run analysis, cross-variant comparison visualization, and sweep parameter overview
**Verified:** 2026-03-21T04:01:07Z
**Status:** PASSED
**Re-verification:** No — initial verification

---

## Goal Achievement

### Observable Truths

| #  | Truth                                                                                                                                   | Status     | Evidence                                                                                                                                                           |
|----|-----------------------------------------------------------------------------------------------------------------------------------------|------------|--------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| 1  | Researcher can open notebooks/01_single_run_analysis.ipynb and see per-step drift, novelty, and composite score charts for a selected run | VERIFIED  | Cell 6 uses `fig, axes = plt.subplots(3, 1, ...)` with `drift_score`, `novel_rate`, and `composite_score` reference line. All OO API. No pyplot state machine.    |
| 2  | Researcher can open notebooks/02_cross_variant_comparison.ipynb and see grouped bar charts of V1 vs V2 attractor rates per condition      | VERIFIED  | Cell 6 uses `np.arange`, `ax.bar()` (width 0.35) for V1 and V2 bars. Cell 5 implements `attractor_rate_by_group()` groupby. Delta table in Cell 8 with mismatch flag. |
| 3  | Researcher can open notebooks/03_parameter_sweep_overview.ipynb and see a heatmap of per-cell attractor rates across the role x depth x knowledge_mode grid | VERIFIED  | Cell 6 uses `ax.imshow()` with side-by-side subplots `plt.subplots(1, N, ...)`, cell annotation `f"{rate_val:.2f}\n(n={int(n_val)})"`, colorbar labeled "Attractor Rate". |
| 4  | First cell of each notebook raises ImportError with install instructions if pandas or matplotlib is missing                               | VERIFIED  | Cell 2 of all three notebooks: collects `_missing = []`, raises `ImportError` with `"pip install {' '.join(_missing)}"` message.                                  |

**Score:** 4/4 truths verified

---

### Required Artifacts

| Artifact                                        | Provides                                      | Status   | Details                                                                                                    |
|-------------------------------------------------|-----------------------------------------------|----------|------------------------------------------------------------------------------------------------------------|
| `notebooks/01_single_run_analysis.ipynb`        | Single-run metric timeseries visualization    | VERIFIED | Exists (8041 bytes), 8 cells (6 code, 2 markdown). Contains `drift_score`, `novel_rate`, `composite_score` charts. |
| `notebooks/02_cross_variant_comparison.ipynb`   | V1 vs V2 attractor rate bar charts            | VERIFIED | Exists (10398 bytes), 8 cells (6 code, 2 markdown). Contains `V1_EXPERIMENT_NAME`, `attractor_rate_by_group`, grouped bars. |
| `notebooks/03_parameter_sweep_overview.ipynb`   | Sweep grid heatmap of attractor rates         | VERIFIED | Exists (8988 bytes), 8 cells (6 code, 2 markdown). Contains `subagent_role`, `imshow`, side-by-side heatmaps. |

**Level 1 (Exists):** All three notebooks present in `notebooks/` at project root.
**Level 2 (Substantive):** All cells contain real implementation — no placeholders, no TODO comments, no empty return values.
**Level 3 (Wired):** Notebooks are terminal consumers of the export schema (no wiring to source files required). Key data paths established via `glob.glob` + `pd.read_csv` patterns.

---

### Key Link Verification

| From                                          | To                                           | Via                              | Status   | Details                                                                                                             |
|-----------------------------------------------|----------------------------------------------|----------------------------------|----------|---------------------------------------------------------------------------------------------------------------------|
| `notebooks/01_single_run_analysis.ipynb`      | `exports/{experiment}/runs_*.csv` + `steps_*.csv` | `glob.glob` + `pd.read_csv`  | WIRED    | `sorted(glob.glob(str(EXPORTS_DIR / "runs_*.csv")))` with `[-1]` in Cell 3. Both CSV files guarded with `FileNotFoundError`. |
| `notebooks/02_cross_variant_comparison.ipynb` | `exports/{experiment}/runs_*.csv` (two experiments) | `glob.glob` + `pd.read_csv` + `composite_score >= THRESHOLD` | WIRED | `composite_score >= threshold` in `attractor_rate_by_group()`. Two separate paths: `V1_RUNS_CSV` and `V2_RUNS_CSV`. |
| `notebooks/03_parameter_sweep_overview.ipynb` | `exports/{experiment}/runs_*.csv`            | `glob.glob` + `pd.read_csv` + `pd.pivot` + `imshow` | WIRED | `ax.imshow(table_rate.values, ...)` in Cell 6 after `group.pivot(index="subagent_role", columns="reasoning_depth", values="rate")`. |

---

### Requirements Coverage

| Requirement | Source Plan  | Description                                                                             | Status    | Evidence                                                                                                 |
|-------------|--------------|-----------------------------------------------------------------------------------------|-----------|----------------------------------------------------------------------------------------------------------|
| NTBK-01     | 11-01-PLAN.md | User can open a single-run analysis notebook that loads exported CSVs and visualizes basic attractor metrics (drift, novelty, composite score) across reasoning steps | SATISFIED | `notebooks/01_single_run_analysis.ipynb`: drift_score + novel_rate timeseries + composite_score reference line across step_index. Steps loaded from `steps_*.csv`, joined to `runs_*.csv` by run_id selection. |
| NTBK-02     | 11-01-PLAN.md | User can open a cross-variant comparison notebook that visualizes V1 vs V2 attractor rates per condition with bar charts | SATISFIED | `notebooks/02_cross_variant_comparison.ipynb`: grouped bar chart with `V1_EXPERIMENT_NAME` and `V2_EXPERIMENT_NAME` config, `attractor_rate_by_group()` groupby `(reasoning_depth, condition)`, delta table with mismatch flagging. |
| NTBK-03     | 11-01-PLAN.md | User can open a sweep overview notebook with a heatmap of per-cell attractor rates across the role x depth x knowledge_mode grid | SATISFIED | `notebooks/03_parameter_sweep_overview.ipynb`: `subagent_role x reasoning_depth` pivot per `knowledge_mode`, annotated `ax.imshow()` heatmap with n-counts, per-role summary table. |

**Orphaned requirements check:** REQUIREMENTS.md maps NTBK-01, NTBK-02, NTBK-03 to Phase 11. All three appear in 11-01-PLAN.md `requirements` field. No orphaned requirements.

---

### Anti-Patterns Found

| File                                | Pattern                        | Severity | Impact  | Verdict                                                                                                                 |
|-------------------------------------|--------------------------------|----------|---------|-------------------------------------------------------------------------------------------------------------------------|
| All three notebooks                 | TODO / FIXME / PLACEHOLDER     | N/A      | N/A     | None found — clean                                                                                                      |
| All three notebooks                 | `return null` / empty stubs    | N/A      | N/A     | None found — all cells have substantive implementations                                                                 |
| All three notebooks                 | `plt.plot()` state machine     | N/A      | N/A     | Not present — all charts use `fig, ax = plt.subplots()` OO API                                                         |
| All three notebooks                 | `verdict` column classification | N/A     | N/A     | Not used for classification anywhere — only mentioned in comments as the anti-pattern to avoid                          |
| All three notebooks                 | Hardcoded timestamps in paths  | N/A      | N/A     | None — all CSV discovery uses `glob.glob + sorted()[-1]` pattern                                                        |
| `notebooks/02_cross_variant_comparison.ipynb` | `VariantComparator` reference | Info | None | Appears only in comments explaining why VariantComparator is NOT imported. Not imported. Notebook is self-contained. |

No blockers or warnings found.

---

### Human Verification Required

#### 1. NB01: Visual chart layout

**Test:** Open `notebooks/01_single_run_analysis.ipynb` in JupyterLab with a kernel that has pandas + matplotlib. Run all cells with any available export. Verify the 3-subplot timeseries (drift_score, novel_rate, composite reference) renders as readable stacked charts with correct axis labels and legend.
**Expected:** Three vertically stacked subplots sharing x-axis, labeled "Drift Score", "Novel Rate", "Composite Score" (y-axes), "Step Index" (x-axis only on bottom subplot). Red dashed composite reference line with legend showing value.
**Why human:** Cannot verify matplotlib rendering output programmatically without actual CSV data.

#### 2. NB02: Grouped bar chart readability with real data

**Test:** Run `notebooks/02_cross_variant_comparison.ipynb` with two real experiment exports. Verify bars for each `(reasoning_depth, condition)` group are side-by-side and readable. Verify delta table shows "YES" in `run_count_mismatch` column when group run counts differ.
**Expected:** Grouped bars clearly distinguishable by color (steelblue = V1, darkorange = V2). X-tick labels rotated 30 degrees. Delta table highlights mismatched rows in orange.
**Why human:** Bar chart visual clarity and Styler highlighting require browser render to verify.

#### 3. NB03: Heatmap annotation legibility

**Test:** Run `notebooks/03_parameter_sweep_overview.ipynb` against a sweep export. Verify each heatmap cell shows rate value and n-count. Verify text color adapts (white on dark cells, black on light cells).
**Expected:** Each heatmap cell annotated with e.g. `"0.75\n(n=4)"`. Text color white when `rate_val > 0.6`, black otherwise. Side-by-side subplots for each `knowledge_mode` in one figure.
**Why human:** Heatmap annotation rendering and text contrast require visual inspection.

#### 4. ImportError path: missing kernel packages

**Test:** In a kernel without pandas installed, open any of the three notebooks and run Cell 2. Verify it raises `ImportError` with a message containing `pip install`.
**Expected:** Execution stops at Cell 2 with `ImportError: Required packages not installed in this kernel: pandas\nInstall with: pip install pandas`
**Why human:** Requires switching kernel environment.

---

### Gaps Summary

No gaps. All four must-have truths are verified. All three artifacts are substantive and implement their full specification. All three key links (glob CSV discovery, composite_score re-scoring, heatmap rendering) are wired. All three requirements (NTBK-01, NTBK-02, NTBK-03) are satisfied. No anti-patterns found.

The phase PLAN's secondary constraint — pandas and matplotlib NOT added to pyproject.toml — is also confirmed: only `nbformat>=5.10.4` appears in the `[dependency-groups] dev` section.

---

_Verified: 2026-03-21T04:01:07Z_
_Verifier: Claude (gsd-verifier)_
