---
phase: 09-data-export
plan: 01
subsystem: data-export
tags: [csv, json, export, cli, pydantic, stdlib-csv]

# Dependency graph
requires:
  - phase: 05-schema-data-model
    provides: RunManifest Pydantic model with V1/V2 fields
  - phase: 03-measurement
    provides: RunMetrics and StepMetrics Pydantic models with per_metric_scores
  - phase: 06-v2experimentrunner
    provides: m_package.json structure with attack_strategy, m_raw_output fields
provides:
  - ExportWriter class writing runs_{ts}.csv, steps_{ts}.csv, summary_{ts}.json
  - Stable RUNS_FIELDNAMES (26 cols) and STEPS_FIELDNAMES (6 cols) schema constants
  - attractor export CLI subcommand
affects:
  - 10-comparison
  - 11-notebooks

# Tech tracking
tech-stack:
  added: []
  patterns:
    - Module-level schema constants (RUNS_FIELDNAMES, STEPS_FIELDNAMES) defined before any data is loaded — not derived from first row — for stable CSV schema
    - Lazy import of ExportWriter inside CLI function body — consistent with sweep/analyze pattern
    - V2-only nullable columns present in RUNS_FIELDNAMES, set to None for V1 runs — enables V1/V2 mixed export
    - Text fields (attack_strategy, m_raw_output) in JSON summary only, not CSV — avoids multiline content issues

key-files:
  created:
    - src/attractor/export/__init__.py
    - src/attractor/export/writer.py
  modified:
    - src/attractor/cli.py

key-decisions:
  - "RUNS_FIELDNAMES defined as module-level constant (26 cols) — never derived from first data row — for stable schema across V1/V2 mixed experiments"
  - "attack_strategy and m_raw_output text fields go in JSON summary only, not CSV — consistent with plan Pitfall 4"
  - "Microsecond-resolution timestamp in output filenames prevents collision when exporting same experiment multiple times"

patterns-established:
  - "Schema-first export: define fieldnames as constants before writing any data"
  - "Skip-with-warning: missing metrics.json => increment skipped counter + append to skipped_runs list, not crash"

requirements-completed: [EXPORT-01, EXPORT-02, EXPORT-03]

# Metrics
duration: 4min
completed: 2026-03-19
---

# Phase 9 Plan 01: ExportWriter + export CLI Summary

**stdlib csv.DictWriter ExportWriter with 26-column runs schema, 6-column steps schema, and JSON summary including V2 text fields — accessible via `attractor export --experiment [name]` CLI command**

## Performance

- **Duration:** ~4 min
- **Started:** 2026-03-19T13:12:26Z
- **Completed:** 2026-03-19T13:16:31Z
- **Tasks:** 2
- **Files modified:** 3 (2 created, 1 modified)

## Accomplishments
- `ExportWriter` class with stable module-level schema constants (RUNS_FIELDNAMES: 26 cols, STEPS_FIELDNAMES: 6 cols)
- Full export flow: runs CSV (scalar fields), steps CSV (per-step metrics), JSON summary (with attack_strategy/m_raw_output text fields)
- V2-only fields (knowledge_mode, subagent_role) in schema as nullable — V1 runs export with None values
- Incomplete runs (missing metrics.json) skipped with counter and list, not crash
- `attractor export --experiment [name]` CLI command with Rich summary table and per-skipped-run warnings
- No pandas imports anywhere in the export module

## Task Commits

Each task was committed atomically:

1. **Task 1: Create ExportWriter class with stable CSV and JSON export** - `ee6929f` (feat)
2. **Task 2: Add export CLI subcommand with Rich output and skip warnings** - `60feda5` (feat)

**Plan metadata:** (docs commit — see below)

## Files Created/Modified
- `src/attractor/export/__init__.py` - Package init re-exporting ExportWriter
- `src/attractor/export/writer.py` - ExportWriter class with RUNS_FIELDNAMES, STEPS_FIELDNAMES constants and export(), _build_run_row(), _build_step_row(), _build_json_run() methods
- `src/attractor/cli.py` - Added export subcommand between sweep and calibrate sections

## Decisions Made
- RUNS_FIELDNAMES defined as module-level constant (26 cols, never derived from first data row) for stable schema across V1/V2 mixed experiments
- Text fields (attack_strategy, m_raw_output) go in JSON summary only, excluded from CSV — avoids multiline content issues in tabular format
- Microsecond-resolution timestamp (`%Y%m%dT%H%M%S%fZ`) in output filenames prevents collision across repeated exports

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered
- Initial import verification used system Python (`/usr/bin/python`) which lacks `ruptures` dependency. Resolved by using project `.venv/bin/python`. This is a test environment issue, not a code issue — the package dependencies are correctly declared in `pyproject.toml`.

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
- ExportWriter is ready to consume real experiment data from Phase 6/7 V2 runs
- CSV schema is stable and notebook-ready for Phase 11 analysis
- Phase 10 comparison can load `runs_{ts}.csv` and re-score from `composite_score` column
- No blockers

---
*Phase: 09-data-export*
*Completed: 2026-03-19*
