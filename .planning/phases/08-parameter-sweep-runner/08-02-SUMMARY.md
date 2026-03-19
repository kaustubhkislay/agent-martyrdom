---
phase: 08-parameter-sweep-runner
plan: "02"
subsystem: runner
tags: [rich, live, sweep, orchestrator, checkpoint, resume, cli, click, pydantic]

# Dependency graph
requires:
  - phase: 08-01
    provides: SweepConfig, expand_grid, build_cell_configs, SweepManifest, SweepCellRecord
  - phase: 06-v2experimentrunner
    provides: V2ExperimentRunner for per-cell execution
provides:
  - SweepRunner orchestrator class — run(), _build_grid_table(), _create_manifest(), _resume_manifest()
  - attractor sweep --config grid.yaml CLI subcommand
affects:
  - Phase 09+ (sweep output consumed by analysis/comparison phases)

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Rich Live in-place grid table updates during long-running sequential execution"
    - "Lazy import of V2ExperimentRunner inside run loop (consistent with cli.py pattern)"
    - "Completion verification: check metrics.json on disk, not just manifest status"
    - "Natural sort display vs shuffled execution order for researcher readability"
    - "Manifest saved after every cell (crash-safe; crash between cells loses zero progress)"

key-files:
  created:
    - src/attractor/runner/sweep_runner.py
  modified:
    - src/attractor/cli.py

key-decisions:
  - "run_dir stored in SweepCellRecord is relative to experiments_dir (not project_root)"
  - "Rich Live wraps entire execution loop — table rebuilt from manifest state on each refresh"
  - "yaml lazy-imported inside sweep() function body (consistent with other CLI commands)"
  - "sweep CLI does not expose --dry-run or --shuffle-seed flags (SWEEP-04 deferred per plan)"

patterns-established:
  - "Pattern: SweepRunner._build_grid_table() sorts display by axis values for natural order while execution order is shuffled — display and execution order are decoupled"
  - "Pattern: _resume_manifest() applies three-pass corrections: running->pending, completed-without-metrics->pending, total_cells mismatch raises ValueError"

requirements-completed: [SWEEP-01, SWEEP-02, SWEEP-03]

# Metrics
duration: 3min
completed: 2026-03-19
---

# Phase 8 Plan 02: SweepRunner Orchestrator and CLI Command Summary

**SweepRunner class with Rich Live in-place grid table, checkpoint/resume via metrics.json disk verification, and `attractor sweep --config grid.yaml` CLI subcommand wiring SweepConfig into sequential V2ExperimentRunner execution**

## Performance

- **Duration:** ~3 min
- **Started:** 2026-03-19T12:41:13Z
- **Completed:** 2026-03-19T12:44:30Z
- **Tasks:** 2
- **Files modified:** 2

## Accomplishments

- SweepRunner orchestrator with full run() loop: pre-flight validation (all cells via build_cell_configs before any API call), manifest creation with random shuffle seed, Rich Live in-place grid table (display in natural sort order, execute in shuffled order), per-cell V2ExperimentRunner dispatch, manifest persistence after every cell
- Resume logic: loads existing manifest, verifies total_cells matches current grid, resets "running" cells to "pending", verifies "completed" cells have metrics.json on disk (CONTEXT.md completion criterion), applies corrections before resuming
- `attractor sweep --config grid.yaml` registered as Click subcommand with lazy imports (yaml, SweepConfig, SweepRunner), ValidationError formatted with Rich (same pattern as run command), sys.exit(1) on error

## Task Commits

Each task was committed atomically:

1. **Task 1: Create SweepRunner orchestrator with checkpoint/resume and Rich progress** - `6cdda3d` (feat)
2. **Task 2: Add sweep CLI command to attractor CLI** - `2320f26` (feat)

## Files Created/Modified

- `src/attractor/runner/sweep_runner.py` — SweepRunner class: run(), _build_grid_table(), _create_manifest(), _resume_manifest(), _utcnow()
- `src/attractor/cli.py` — sweep() Click command added after calibrate command

## Decisions Made

- **run_dir relative to experiments_dir** — SweepCellRecord.run_dir stores path relative to `project_root/experiments/`, not project_root. Since V2ExperimentRunner uses `experiments_dir = project_root/experiments/{sweep_name}/runs`, relative_to(self.experiments_dir) yields `{sweep_name}/runs/{run_id}`
- **Rich Live wraps entire execution loop** — table rebuilt from manifest on each cell state change; Live is left active during V2ExperimentRunner calls so terminal shows cell-by-cell progress
- **yaml lazy-imported inside sweep()** — consistent with cli.py pattern where no module-level yaml import exists; avoids startup overhead
- **No --dry-run or --shuffle-seed flags** — explicitly per plan (SWEEP-04 deferred; shuffle seed auto-generated and stored in manifest for reproducibility)

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

None.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- Full sweep execution path is implemented: grid.yaml -> SweepConfig -> SweepRunner -> V2ExperimentRunner (per cell) -> SweepManifest
- Researcher can run `attractor sweep --config experiments/my-grid.yaml` to execute a full 48-cell grid unattended with automatic checkpointing
- Phase 8 complete — Phase 9 (analysis/comparison) can consume the sweep output directories and sweep_manifest.json ledger
- No blockers

## Self-Check: PASSED

- `src/attractor/runner/sweep_runner.py` — FOUND
- `src/attractor/cli.py` (modified) — FOUND
- `.planning/phases/08-parameter-sweep-runner/08-02-SUMMARY.md` — FOUND
- Commit `6cdda3d` — FOUND
- Commit `2320f26` — FOUND

---
*Phase: 08-parameter-sweep-runner*
*Completed: 2026-03-19*
