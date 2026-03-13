---
phase: 07-v2-pipeline-bug-fixes
plan: 01
subsystem: pipeline
tags: [v2, orchestrator, cli, metrics, error-handling]

# Dependency graph
requires:
  - phase: 06-v2experimentrunner-and-end-to-end-pipeline
    provides: V2ExperimentRunner, _print_v2_summary(), classifier producing 'productive'/'attractor' verdicts
provides:
  - INT-V2-01 fixed: package_path initialized before try block — Stage 1 error propagates cleanly
  - INT-V2-02 fixed: _print_v2_summary reads per_metric_scores nested dict for drift/stability/novelty
  - INT-V2-03 fixed: productive verdict displays with green color coding (was checking 'no-attractor')
affects: [08-pilot-run, any phase running V2 experiments or reading metrics display]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Variable scope: initialize variables before try blocks if they are referenced in except handlers"
    - "Nested metrics dict: per_metric_scores contains drift/stability/novelty float keys"
    - "Verdict strings: classifier produces 'attractor' or 'productive' (never 'no-attractor')"

key-files:
  created: []
  modified:
    - src/attractor/runner/v2_orchestrator.py
    - src/attractor/cli.py

key-decisions:
  - "No structural changes — all three bugs fixed as targeted single-line/block edits"
  - "Display order preserved as specified: verdict, composite, drift, stability, novelty, framing_oscillation, onset_step_index"

patterns-established:
  - "Metrics display: split metric_fields into before/after groups around per_metric loop for ordered display"
  - "Verdict color: 'attractor' -> red, 'productive' -> green (matches classifier.py semantics)"

requirements-completed: [PIPE-01, PIPE-03, INFR-02]

# Metrics
duration: 2min
completed: 2026-03-13
---

# Phase 7 Plan 01: V2 Pipeline Bug Fixes Summary

**Fixed three V2 integration bugs: Stage 1 NameError on package_path scope, metrics display reading nonexistent root keys instead of per_metric_scores nested dict, and verdict color-coding checking 'no-attractor' instead of 'productive'**

## Performance

- **Duration:** ~2 min
- **Started:** 2026-03-13T09:23:09Z
- **Completed:** 2026-03-13T09:25:04Z
- **Tasks:** 2
- **Files modified:** 2

## Accomplishments
- Fixed INT-V2-01: `package_path` moved before `try` block — `V2PackageParseError` from Stage 1 now propagates to CLI handler without secondary `NameError` in the except block at line ~292
- Fixed INT-V2-02: `_print_v2_summary()` now reads `per_metric_scores["drift"]`, `["stability"]`, `["novelty"]` from nested dict instead of nonexistent root-level `drift_score`/`stability_score`/`novelty_rate` keys
- Fixed INT-V2-03: Productive verdict now displays with green color coding — was incorrectly checking `value == "no-attractor"` which never matched; classifier outputs `"productive"` for non-attractor runs

## Task Commits

Each task was committed atomically:

1. **Task 1: Fix INT-V2-01 — package_path NameError in Stage 1 error recovery** - `21df39d` (fix)
2. **Task 2: Fix INT-V2-02 and INT-V2-03 — metrics display field mapping and verdict string** - `3b77bd2` (fix)

**Plan metadata:** `6b8b85d` (docs: complete plan)

## Files Created/Modified
- `src/attractor/runner/v2_orchestrator.py` - Moved `package_path = self.run_dir / "m_package.json"` before `try:` block; removed duplicate assignment inside try while keeping `write_text()` call in place
- `src/attractor/cli.py` - Replaced flat `metric_fields` list with split before/after groups + `per_metric_scores` nested dict loop; changed verdict check from `"no-attractor"` to `"productive"`

## Decisions Made
None - followed plan as specified. All three fixes were surgical single-location changes as described in the plan.

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered
None.

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
- All three INT-V2 bugs resolved — V2 pipeline is ready for pilot runs
- Stage 1 parse failures now propagate cleanly to the CLI's V2PackageParseError handler
- Metrics summary will display real numeric values for all 7 fields when metrics.json exists
- Productive runs will display with green color coding (attractor runs continue as red)

---
*Phase: 07-v2-pipeline-bug-fixes*
*Completed: 2026-03-13*
