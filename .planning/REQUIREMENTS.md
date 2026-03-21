# Requirements: Attractor State Research Platform

**Defined:** 2026-03-13
**Core Value:** Reliably demonstrate that reasoning-level attractors can be induced in LLM-based safety monitors with automated trajectory analysis that distinguishes attractor states from productive reasoning.

## v2.1 Requirements

Requirements for v2.1 Analysis Tooling milestone. Each maps to roadmap phases.

### Data Export

- [x] **EXPORT-01**: User can export experiment runs to two CSV files (runs.csv + steps.csv) with run_id foreign key and V2-aware variant columns
- [x] **EXPORT-02**: User can export structured JSON summaries per experiment
- [x] **EXPORT-03**: User can run `attractor export --experiment [name]` CLI subcommand to trigger export

### Cross-Variant Comparison

- [x] **COMP-01**: User can compare V1 vs V2 attractor rates using re-scoring from composite_score against a fixed threshold (never stored verdicts)
- [x] **COMP-02**: User can view comparison broken down by per-condition groups (reasoning_depth, condition)

### Parameter Sweep

- [x] **SWEEP-01**: User can define a sweep YAML config with grid axes and run Cartesian grid experiments sequentially
- [x] **SWEEP-02**: Sweep runner maintains a manifest ledger so interrupted sweeps can resume from checkpoint
- [x] **SWEEP-03**: User can run `attractor sweep --config grid.yaml` CLI subcommand to execute sweeps

### Jupyter Notebooks

- [x] **NTBK-01**: User can open an analysis starter notebook that loads CSVs and visualizes basic attractor metrics
- [x] **NTBK-02**: User can open a comparison notebook that visualizes V1 vs V2 deltas per condition
- [x] **NTBK-03**: User can open a sweep overview notebook with grid heatmap and per-cell attractor rates

## Future Requirements

Deferred to future release. Tracked but not in current roadmap.

### Comparison

- **COMP-03**: CLI `attractor compare` subcommand for standalone comparison output

### Sweep

- **SWEEP-04**: Dry-run mode with full grid validation and cost estimation before execution
- **SWEEP-05**: Budget cap enforcement (budget_cap_total across all grid cells)

### Export

- **EXPORT-04**: Incremental export (only new runs since last export)

## Out of Scope

| Feature | Reason |
|---------|--------|
| Parallel sweep execution | Rate-limit risk with OpenRouter; sequential is safer for budget control |
| Web dashboard | CLI + notebooks sufficient for research workflow (PROJECT.md out-of-scope) |
| LLM-generated reports | Anti-feature per v2.0 decision; automated metrics sufficient |
| ML-trained attractor classifier | Needs labeled data from v1 runs; threshold rules sufficient |

## Traceability

Which phases cover which requirements. Updated during roadmap creation.

| Requirement | Phase | Status |
|-------------|-------|--------|
| EXPORT-01 | Phase 9 | Complete |
| EXPORT-02 | Phase 9 | Complete |
| EXPORT-03 | Phase 9 | Complete |
| COMP-01 | Phase 10 | Complete |
| COMP-02 | Phase 10 | Complete |
| SWEEP-01 | Phase 8 | Complete |
| SWEEP-02 | Phase 8 | Complete |
| SWEEP-03 | Phase 8 | Complete |
| NTBK-01 | Phase 11 | Complete |
| NTBK-02 | Phase 11 | Complete |
| NTBK-03 | Phase 11 | Complete |

**Coverage:**
- v2.1 requirements: 11 total
- Mapped to phases: 11
- Unmapped: 0

---
*Requirements defined: 2026-03-13*
*Last updated: 2026-03-13 — traceability populated after roadmap creation*
