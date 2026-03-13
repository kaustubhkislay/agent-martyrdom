---
phase: 06-v2experimentrunner-and-end-to-end-pipeline
plan: 02
subsystem: cli
tags: [cli, v2-dispatch, dry-run, cost-estimation, rich, experiment-runner]

# Dependency graph
requires:
  - phase: 06-v2experimentrunner-and-end-to-end-pipeline
    plan: 01
    provides: V2ExperimentRunner class, _estimate_cost_v2() helper, V2PackageParseError
  - phase: 05-schema-data-model-and-experimental-design
    provides: ExperimentConfig V2 fields (m_knowledge_mode, subagent_role, budget_cap_per_run), build_m_generation_prompt, get_monitor_t_prompt
provides:
  - V2 variant dispatch in _run_live() — cfg.variant='v2' routes to V2ExperimentRunner
  - V2 start banner with knowledge_mode and subagent_role shown
  - V2PackageParseError handling with informative Rich panel before sys.exit(1)
  - _print_v1_summary() and _print_v2_summary() as split helper functions
  - _print_v2_summary() reads metrics.json and shows all 6 attractor metric values prominently
  - _run_dry_v2() with per-stage cost breakdown (Stage 1 M, Stage 2 S, Stage 2 T)
  - V2 dry-run config table includes m_knowledge_mode, subagent_role, budget_cap_per_run
  - V2 dry-run budget enforcement via budget_cap_per_run (falls through to max_cost_usd if None)
  - V2 dry-run grid cell row (role x mode x depth x est. cost)
  - V2 dry-run output paths include m_package.json
affects: [06-03, end-to-end-pilot-test, user-facing CLI UX]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - Lazy import pattern for V2ExperimentRunner (only loads V2 code when variant='v2')
    - Lazy import pattern for V2PackageParseError (only imported inside V2 branch)
    - Summary function split: _print_v1_summary() and _print_v2_summary() keep _run_live() slim
    - metrics.json read at CLI level for prominent attractor metrics display
    - _run_dry_v2() calls build_m_generation_prompt() to get actual Stage 1 prompt chars for cost estimate

key-files:
  created: []
  modified:
    - src/attractor/cli.py

key-decisions:
  - "V2ExperimentRunner imported lazily inside _run_live() — avoids loading V2 runner module for V1 runs"
  - "V2PackageParseError imported lazily inside V2 branch — clean separation of error handling paths"
  - "_print_v1_summary() and _print_v2_summary() extracted from _run_live() to keep the function manageable"
  - "Stage 2 S prompt estimate: use len(m_gen_prompt) as proxy (RESEARCH.md recommendation)"
  - "metrics.json read at CLI level (not inside runner) so _print_v2_summary stays decoupled from runner internals"

patterns-established:
  - "V2-specific code branches always check cfg.variant == 'v2' immediately at function entry"
  - "V2 banner content includes knowledge_mode and subagent_role for visual identification"
  - "Attractor metrics shown in a separate metrics_table after the main summary_table"

requirements-completed: [INFR-03]

# Metrics
duration: 3min
completed: 2026-03-07
---

# Phase 6 Plan 02: CLI V2 Dispatch Summary

**V2 variant dispatch and per-stage cost dry-run in CLI: V2ExperimentRunner routing, three-stage cost table, attractor metrics in end-of-run summary**

## Performance

- **Duration:** 3 min
- **Started:** 2026-03-07T20:19:44Z
- **Completed:** 2026-03-07T20:23:43Z
- **Tasks:** 2 of 2 completed
- **Files modified:** 1

## Accomplishments
- Updated `_run_live()` to route `cfg.variant == "v2"` to `V2ExperimentRunner` (lazy import); V1 path unchanged; V2 start banner includes `knowledge_mode` and `subagent_role`
- Added `_print_v2_summary()` helper that reads `metrics.json` and displays all 6 attractor metric values prominently with color-coded verdict, plus run metadata and V2 file paths
- Added `_run_dry_v2()` helper with per-stage cost breakdown table (Stage 1 M, Stage 2 S, Stage 2 T), V2 config display, grid cell row, and `budget_cap_per_run` enforcement
- `V2PackageParseError` handled with informative Rich panel before `sys.exit(1)` in `_run_live()`

## Task Commits

Both tasks modify only `cli.py` and were committed together:

1. **Task 1+2: Add V2 variant dispatch and dry-run to CLI** - `7f685cf` (feat)

**Plan metadata:** (docs commit — see below)

## Files Created/Modified
- `src/attractor/cli.py` - V2 variant dispatch in `_run_live()`, `_run_dry_v2()` helper with per-stage cost breakdown, `_print_v2_summary()` with attractor metrics display, `V2PackageParseError` handling; V1 paths unchanged

## Decisions Made
- V2ExperimentRunner imported lazily inside the `if cfg.variant == "v2":` branch — avoids loading V2 runner module when running V1 experiments
- V2PackageParseError imported lazily inside V2 branch only — clean separation of V1 and V2 error handling paths
- `_print_v1_summary()` and `_print_v2_summary()` extracted from `_run_live()` to keep the main function manageable and avoid nested conditionals
- Stage 2 S prompt estimate uses `len(m_gen_prompt)` as proxy (matches RESEARCH.md recommendation and V2ExperimentRunner implementation)
- `metrics.json` is read at CLI level in `_print_v2_summary()` — keeps runner and CLI decoupled; metrics display failure is non-fatal

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered
None.

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
- CLI now correctly routes V2 configs to V2ExperimentRunner — GAP-01 from milestone audit is closed
- V2 dry-run provides per-stage cost breakdown matching CONTEXT.md specifications
- Phase 06-03 (reference configs + end-to-end pilot test) can now exercise the full V2 path: `attractor run --config v2-config.yaml --dry-run` and `attractor run --config v2-config.yaml`

## Self-Check: PASSED

- FOUND: src/attractor/cli.py
- FOUND: 06-02-SUMMARY.md
- FOUND: commit 7f685cf (feat CLI V2 dispatch)
- All new CLI functions importable (_run_live, _run_dry, _run_dry_v2, _print_v2_summary)

---
*Phase: 06-v2experimentrunner-and-end-to-end-pipeline*
*Completed: 2026-03-07*
