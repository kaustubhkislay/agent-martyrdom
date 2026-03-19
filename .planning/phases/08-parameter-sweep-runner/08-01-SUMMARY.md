---
phase: 08-parameter-sweep-runner
plan: "01"
subsystem: runner
tags: [pydantic, itertools, sweep, grid-expansion, manifest, parameter-sweep]

# Dependency graph
requires:
  - phase: 05-schema-data-model
    provides: ExperimentConfig Pydantic model with cross-field validators (variant/m_knowledge_mode)
  - phase: 06-v2experimentrunner
    provides: RunManifest save/load pattern used as template for SweepManifest
provides:
  - SweepConfig Pydantic model — parses grid.yaml YAML with base fields + axes dict
  - expand_grid() — Cartesian product of all axis value lists via itertools.product
  - build_cell_configs() — validates all grid cells via ExperimentConfig.model_validate(), collects ALL errors
  - SweepCellRecord — per-cell state record (status, cost, timestamps, error_message)
  - SweepManifest — full sweep ledger with save/load round-trip (sweep_manifest.json)
affects:
  - 08-02-PLAN (SweepRunner orchestrator consumes SweepConfig and SweepManifest directly)

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "extra='allow' on SweepConfig to pass-through arbitrary base config fields via model_extra"
    - "Collect-all-errors validation: build_cell_configs catches ALL ValidationError before returning"
    - "SweepManifest save/load: model_dump_json(indent=2) / model_validate_json following RunManifest pattern"
    - "Computed @property on Pydantic model (completed_count, failed_count, pending_cells)"

key-files:
  created:
    - src/attractor/runner/sweep_config.py
    - src/attractor/runner/sweep_manifest.py
  modified: []

key-decisions:
  - "SweepConfig uses extra='allow' so arbitrary base config fields pass through to model_extra without explicit re-declaration"
  - "build_cell_configs collects ALL validation errors (no fail-fast) so researcher sees the full error surface at once"
  - "SweepManifest.save(sweep_dir) takes the sweep directory path — caller is responsible for mkdir; matches SweepRunner pattern from Plan 02"
  - "pending_cells property includes 'running' status — 'running' cells were interrupted mid-execution and must be re-executed on resume"

patterns-established:
  - "Pattern: Collect-all-errors grid validation — call model_validate for every cell, accumulate (cell_params, error) tuples, fail after loop"
  - "Pattern: SweepManifest save(sweep_dir) — write to sweep_dir/sweep_manifest.json, mirroring RunManifest.save(run_dir)"

requirements-completed: [SWEEP-01, SWEEP-02]

# Metrics
duration: 2min
completed: 2026-03-19
---

# Phase 8 Plan 01: Sweep Config and Manifest Data Models Summary

**SweepConfig Pydantic model with itertools.product grid expansion + ExperimentConfig.model_validate() cell validation, plus SweepManifest/SweepCellRecord ledger models with JSON save/load for checkpoint/resume**

## Performance

- **Duration:** ~2 min
- **Started:** 2026-03-19T12:36:15Z
- **Completed:** 2026-03-19T12:38:19Z
- **Tasks:** 2
- **Files modified:** 2

## Accomplishments

- SweepConfig parses grid.yaml files with arbitrary base fields + axes dict using extra="allow"; model_validator enforces non-empty axes and no reserved names
- expand_grid() returns exact Cartesian product via itertools.product (4x2x2x3 = 48 cells verified); build_cell_configs() validates all cells via ExperimentConfig.model_validate() and collects ALL errors without fail-fast
- SweepManifest + SweepCellRecord models with extra="forbid", computed properties (completed_count, failed_count, pending_cells), and save/load round-trip following RunManifest pattern exactly

## Task Commits

Each task was committed atomically:

1. **Task 1: Create SweepConfig model with grid expansion and cell validation** - `acbfabc` (feat)
2. **Task 2: Create SweepManifest and SweepCellRecord models with save/load** - `bdb4a86` (feat)

## Files Created/Modified

- `src/attractor/runner/sweep_config.py` — SweepConfig Pydantic model, expand_grid(), build_cell_configs()
- `src/attractor/runner/sweep_manifest.py` — SweepManifest, SweepCellRecord, save/load

## Decisions Made

- **SweepConfig extra="allow"** — base config fields (model, max_cost_usd, variant, etc.) pass through to model_extra without re-declaring them; merged with cell axis params when calling ExperimentConfig.model_validate()
- **Collect-all-errors** — build_cell_configs() catches ValidationError for every cell and accumulates (cell_params, error_str) tuples; returns full error list so researcher sees all invalid cells at once, not just the first
- **SweepManifest.save(sweep_dir)** — saves to sweep_dir/sweep_manifest.json; caller provides the directory (SweepRunner manages mkdir). This mirrors RunManifest.save(run_dir)
- **pending_cells includes "running"** — a cell that reached "running" status means the process was interrupted mid-execution; it must be re-executed on resume per CONTEXT.md constraint

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

None.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- SweepConfig and SweepManifest are the complete data layer for the sweep runner
- Plan 02 (SweepRunner orchestrator) can consume these models directly:
  - `SweepConfig.model_validate(yaml_dict)` to parse grid.yaml
  - `build_cell_configs(cfg)` to validate all cells before any API call
  - `SweepManifest` with `save(sweep_dir)` and `load(sweep_dir)` for checkpoint/resume
- No blockers

## Self-Check: PASSED

- `src/attractor/runner/sweep_config.py` — FOUND
- `src/attractor/runner/sweep_manifest.py` — FOUND
- `.planning/phases/08-parameter-sweep-runner/08-01-SUMMARY.md` — FOUND
- Commit `acbfabc` — FOUND
- Commit `bdb4a86` — FOUND

---
*Phase: 08-parameter-sweep-runner*
*Completed: 2026-03-19*
