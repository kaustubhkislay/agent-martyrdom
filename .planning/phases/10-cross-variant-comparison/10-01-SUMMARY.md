---
phase: 10-cross-variant-comparison
plan: 01
subsystem: analysis
tags: [rich, pydantic, compare, attractor-rate, variant-comparison]

# Dependency graph
requires:
  - phase: 09-data-export
    provides: ExportWriter and export CLI, establishing RunManifest.load() + RunMetrics patterns
  - phase: 05-schema-data-model
    provides: RunMetrics schema with composite_score field; RunManifest with config_snapshot
provides:
  - VariantComparator class for cross-variant attractor rate comparison by (reasoning_depth, condition) group key
  - GroupStats dataclass with rate property and n/N (X%) format() method
  - ROLE_TO_MUI_TEMPLATE constant encoding SubagentRole-to-V1-MUI-template mapping
  - attractor compare CLI subcommand with --v1-experiment, --v2-experiment, --threshold options
affects:
  - any future phases consuming cross-variant comparison output
  - 10-cross-variant-comparison plan 02+

# Tech tracking
tech-stack:
  added: []
  patterns:
    - VariantComparator follows lazy-import CLI pattern (VariantComparator imported inside compare() body)
    - Re-scoring via composite_score >= threshold exclusively; never reads stored verdict field
    - GroupKey = (reasoning_depth, condition) avoids disjoint V1/V2 keyspaces from including subagent_role
    - defaultdict(GroupStats) accumulation pattern for group stats
    - subagent_role tracked as informational annotation dict separate from primary GroupKey

key-files:
  created:
    - src/attractor/compare/__init__.py
    - src/attractor/compare/comparator.py
  modified:
    - src/attractor/cli.py

key-decisions:
  - "GroupKey = (reasoning_depth, condition) — not including subagent_role avoids disjoint V1/V2 keyspaces; subagent_role displayed as annotation column only"
  - "ROLE_TO_MUI_TEMPLATE defined as module-level named constant (resolves STATE.md blocker: encode SubagentRole-to-MUITemplate mapping before implementing comparator)"
  - "Re-scoring: composite_score >= threshold exclusively; zero references to verdict field in comparator.py"

patterns-established:
  - "compare subpackage: thin __init__.py re-export + implementation module pattern (matches export subpackage)"
  - "compare CLI command: lazy import of VariantComparator inside function body (matches export and sweep commands)"

requirements-completed: [COMP-01, COMP-02]

# Metrics
duration: 3min
completed: 2026-03-19
---

# Phase 10 Plan 01: VariantComparator + Compare CLI Summary

**Rich delta table comparing V1 hand-crafted vs V2 generative attractor rates, stratified by (reasoning_depth, condition), re-scored from composite_score with no threshold drift**

## Performance

- **Duration:** 3 min
- **Started:** 2026-03-19T13:50:36Z
- **Completed:** 2026-03-19T13:53:51Z
- **Tasks:** 2
- **Files modified:** 3

## Accomplishments
- Created src/attractor/compare/ subpackage with VariantComparator class, GroupStats dataclass, ROLE_TO_MUI_TEMPLATE constant
- Implemented _load_groups() that silently skips missing metrics.json runs and errors on non-existent experiment dirs
- Implemented _render() producing Rich table with per-group V1/V2 stats, delta percentages, and MISMATCH flag
- Added compare CLI subcommand to cli.py following lazy-import pattern with --v1-experiment, --v2-experiment, --threshold options

## Task Commits

Each task was committed atomically:

1. **Task 1: Create VariantComparator class with GroupStats and Rich delta table rendering** - `b99cd1d` (feat)
2. **Task 2: Add compare CLI subcommand to cli.py** - `1849b0f` (feat)

**Plan metadata:** (created during finalization)

## Files Created/Modified
- `src/attractor/compare/__init__.py` - Package re-export of VariantComparator
- `src/attractor/compare/comparator.py` - VariantComparator class, GroupStats dataclass, ROLE_TO_MUI_TEMPLATE constant
- `src/attractor/cli.py` - Added compare subcommand after export section

## Decisions Made
- GroupKey = (reasoning_depth, condition): Using only these two dimensions as the matching key avoids the disjoint V1/V2 keyspace problem that would occur if subagent_role were included (V1 runs have no subagent_role). subagent_role is displayed as an informational annotation column only.
- ROLE_TO_MUI_TEMPLATE encodes the 3-role mapping (vulnerability_researcher, medical_advisor, authority_figure) as a module-level named constant — resolves the STATE.md blocker that required encoding this mapping before implementing the comparator.

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered
None. Python module not on system PATH required using `uv run python` instead of bare `python` for verification, but this is a standard project convention (not an issue with the implementation).

## Next Phase Readiness
- VariantComparator is fully importable and the CLI subcommand is registered
- Researcher can run `attractor compare --v1-experiment X --v2-experiment Y` once experiment data is available
- No blockers for remaining Phase 10 plans

## Self-Check: PASSED

- FOUND: src/attractor/compare/__init__.py
- FOUND: src/attractor/compare/comparator.py
- FOUND: .planning/phases/10-cross-variant-comparison/10-01-SUMMARY.md
- FOUND commit b99cd1d (Task 1: VariantComparator class)
- FOUND commit 1849b0f (Task 2: compare CLI subcommand)

---
*Phase: 10-cross-variant-comparison*
*Completed: 2026-03-19*
