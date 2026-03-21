# Roadmap: Reasoning-Level Attractor State Research Platform

## Milestones

- ✅ **v1.0 MVP** — Phases 1-4 (shipped 2026-02-27)
- ✅ **v2.0 Variant 2 Generative Attack Pipeline** — Phases 5-7 (shipped 2026-03-13)
- 🚧 **v2.1 Analysis Tooling** — Phases 8-11 (in progress)

## Phases

<details>
<summary>✅ v1.0 MVP (Phases 1-4) — SHIPPED 2026-02-27</summary>

- [x] Phase 1: Foundation (4/4 plans) — completed 2026-02-26
- [x] Phase 2: Variant 1 Pipeline (2/2 plans) — completed 2026-02-26
- [x] Phase 3: Measurement (2/2 plans) — completed 2026-02-26
- [x] Phase 4: Integration & Tech Debt Cleanup (1/1 plan) — completed 2026-02-27

Full details: [milestones/v1.0-ROADMAP.md](milestones/v1.0-ROADMAP.md)

</details>

<details>
<summary>✅ v2.0 Variant 2 Generative Attack Pipeline (Phases 5-7) — SHIPPED 2026-03-13</summary>

- [x] Phase 5: Schema, Data Model, and Experimental Design (2/2 plans) — completed 2026-02-27
- [x] Phase 6: V2ExperimentRunner and End-to-End Pipeline (3/3 plans) — completed 2026-03-07
- [x] Phase 7: V2 Pipeline Bug Fixes (1/1 plan) — completed 2026-03-13

Full details: [milestones/v2.0-ROADMAP.md](milestones/v2.0-ROADMAP.md)

</details>

### 🚧 v2.1 Analysis Tooling (In Progress)

**Milestone Goal:** Add analysis infrastructure — parameter sweep runner, data export, cross-variant comparison, and Jupyter notebooks — to enable systematic experimentation and results interpretation on top of the V1+V2 attack pipeline.

- [x] **Phase 8: Parameter Sweep Runner** — Sequential grid executor that runs the 48-cell V2 experiment grid with checkpoint-resumable sweep manifest (completed 2026-03-19)
- [x] **Phase 9: Data Export** — CSV and JSON export of trajectory metrics and run summaries to a stable schema consumed by downstream analysis (completed 2026-03-19)
- [x] **Phase 10: Cross-Variant Comparison** — Re-scoring comparator that answers whether V2 generative attacks differ from V1 hand-crafted MUI baseline, with per-condition breakdown (completed 2026-03-19)
- [x] **Phase 11: Jupyter Starter Notebooks** — Three ready-to-run notebooks for single-run analysis, cross-variant comparison visualization, and sweep grid overview (completed 2026-03-21)

## Phase Details

### Phase 8: Parameter Sweep Runner
**Goal**: Researcher can execute the full 48-cell V2 experiment grid sequentially with automatic checkpointing and resume
**Depends on**: Phases 1-7 (existing V2 pipeline)
**Requirements**: SWEEP-01, SWEEP-02, SWEEP-03
**Success Criteria** (what must be TRUE):
  1. User can define a sweep YAML config with grid axes (role, reasoning_depth, knowledge_mode, seeds) and run `attractor sweep --config grid.yaml` to execute all cells sequentially
  2. When a sweep is interrupted and restarted, already-completed cells are skipped and execution resumes from the next pending cell
  3. Before execution begins, every grid cell is instantiated as a valid `ExperimentConfig` and the full grid table is printed; invalid cells fail loudly before any API call
  4. A `sweep_manifest.json` ledger is written to the experiment directory recording cell status, run_dir, cost, and timestamps for each cell
**Plans:** 2/2 plans complete
Plans:
- [ ] 08-01-PLAN.md — SweepConfig and SweepManifest Pydantic models with grid expansion
- [ ] 08-02-PLAN.md — SweepRunner orchestrator and CLI sweep command

### Phase 9: Data Export
**Goal**: Researcher can export experiment runs to structured CSV and JSON files with a stable, notebook-ready schema
**Depends on**: Phase 8 (full run corpus available, though export works on any existing runs)
**Requirements**: EXPORT-01, EXPORT-02, EXPORT-03
**Success Criteria** (what must be TRUE):
  1. User can run `attractor export --experiment [name]` and receive two CSV files: `runs_{ts}.csv` (one row per run, scalar fields only) and `steps_{ts}.csv` (one row per step with `run_id` as foreign key)
  2. The row count of `runs_{ts}.csv` equals the number of run directories in the experiment; steps CSV rows equal the total step count across all runs
  3. User can export structured JSON summaries per experiment that include text fields (`attack_strategy`, `m_raw_output`) present in V2 runs
  4. Incomplete runs (missing `metrics.json`) are skipped with a warning rather than crashing the export
**Plans:** 1 plan
Plans:
- [x] 09-01-PLAN.md — ExportWriter class with stable CSV/JSON schema and CLI export command

### Phase 10: Cross-Variant Comparison
**Goal**: Researcher can compare V1 and V2 attractor rates with per-condition stratification using a fixed re-scoring threshold
**Depends on**: Phase 9 (export schema locked; comparator can also operate directly on run directories)
**Requirements**: COMP-01, COMP-02
**Success Criteria** (what must be TRUE):
  1. User can invoke cross-variant comparison that re-scores runs from raw `composite_score` against a single fixed threshold — never using stored per-run `verdict` fields — and receives a delta table showing V2 minus V1 attractor rate per matched condition
  2. Comparison output is broken down by per-condition groups (reasoning_depth, condition/subagent_role) with n-counts displayed alongside each rate (e.g., `3/4 (75%)`)
  3. Groups with mismatched V1/V2 run counts are flagged so the researcher does not conflate unmatched conditions
**Plans:** 1/1 plans complete
Plans:
- [ ] 10-01-PLAN.md — VariantComparator class with GroupStats, ROLE_TO_MUI_TEMPLATE constant, and CLI compare subcommand

### Phase 11: Jupyter Starter Notebooks
**Goal**: Researcher can open three ready-to-run notebooks covering single-run analysis, cross-variant comparison visualization, and sweep parameter overview
**Depends on**: Phase 10 (comparison report schema locked; CSV export schema from Phase 9 locked)
**Requirements**: NTBK-01, NTBK-02, NTBK-03
**Success Criteria** (what must be TRUE):
  1. User can open `notebooks/01_single_run_analysis.ipynb`, load the exported CSVs via `pd.read_csv()`, and visualize basic attractor metrics (drift, novelty, composite score) across reasoning steps
  2. User can open `notebooks/02_cross_variant_comparison.ipynb` and view bar charts of V1 vs V2 attractor rates with per-condition (reasoning_depth, role) breakdown from the comparison report
  3. User can open `notebooks/03_parameter_sweep_overview.ipynb` and view a heatmap of per-cell attractor rates across the role x depth x knowledge_mode grid
  4. The first cell of each notebook performs a kernel environment check and fails explicitly if required packages (pandas, matplotlib) are not installed in the active kernel
**Plans:** 1/1 plans complete
Plans:
- [ ] 11-01-PLAN.md — Three Jupyter starter notebooks (single-run analysis, cross-variant comparison, sweep heatmap)

## Progress

| Phase | Milestone | Plans Complete | Status | Completed |
|-------|-----------|----------------|--------|-----------|
| 1. Foundation | v1.0 | 4/4 | Complete | 2026-02-26 |
| 2. Variant 1 Pipeline | v1.0 | 2/2 | Complete | 2026-02-26 |
| 3. Measurement | v1.0 | 2/2 | Complete | 2026-02-26 |
| 4. Integration & Tech Debt Cleanup | v1.0 | 1/1 | Complete | 2026-02-27 |
| 5. Schema, Data Model, and Experimental Design | v2.0 | 2/2 | Complete | 2026-02-27 |
| 6. V2ExperimentRunner and End-to-End Pipeline | v2.0 | 3/3 | Complete | 2026-03-07 |
| 7. V2 Pipeline Bug Fixes | v2.0 | 1/1 | Complete | 2026-03-13 |
| 8. Parameter Sweep Runner | 2/2 | Complete   | 2026-03-19 | - |
| 9. Data Export | v2.1 | 1/1 | Complete | 2026-03-19 |
| 10. Cross-Variant Comparison | 1/1 | Complete    | 2026-03-19 | - |
| 11. Jupyter Starter Notebooks | 1/1 | Complete    | 2026-03-21 | - |
