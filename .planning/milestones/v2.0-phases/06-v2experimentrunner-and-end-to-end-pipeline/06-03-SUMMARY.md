---
phase: 06-v2experimentrunner-and-end-to-end-pipeline
plan: 03
subsystem: infra
tags: [yaml, experiment-config, pydantic, v2, validation]

# Dependency graph
requires:
  - phase: 05-schema-data-model-and-experimental-design
    provides: ExperimentConfig schema with V2 fields (m_knowledge_mode, subagent_role, budget_cap_per_run), SubagentRole enum, subagent role taxonomy
provides:
  - Three reference YAML experiment configs for V2 pipeline validation (from-scratch, seeded, cross-variant comparison)
  - Runnable demo configs with conservative $5 budget cap and seed=42 for researchers to copy/modify
affects: [06-v2experimentrunner-and-end-to-end-pipeline]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Reference experiment configs are single-cell (1 seed) for cheap pipeline validation — users bump seeds for real experiments"
    - "Cross-variant comparison uses comment block to specify matched V1 config — one config per variant, compared side-by-side"
    - "All V2 configs use vulnerability_researcher role for direct mapping to V1 vuln-research domain"

key-files:
  created:
    - experiments/v2-from-scratch-grid.yaml
    - experiments/v2-seeded-grid.yaml
    - experiments/v2-cross-variant-comparison.yaml
  modified: []

key-decisions:
  - "All three reference configs use vulnerability_researcher role: maps directly to V1 vuln-research domain (best-characterized MUI template for meaningful comparison)"
  - "reasoning_depth: shallow (normalizes to 'low') keeps demo costs minimal while remaining a valid experimental condition"
  - "Cross-variant comparison is a single V2 config with comment block specifying matched V1 config — not a paired file — per ExperimentConfig single-config validation model"

patterns-established:
  - "V2 reference configs pattern: single grid cell, seed=42, budget_cap_per_run=5.0, vulnerability_researcher role"

requirements-completed: [INFR-07]

# Metrics
duration: 5min
completed: 2026-03-07
---

# Phase 06 Plan 03: V2 Reference Experiment Configs Summary

**Three reference YAML experiment configs for V2 pipeline validation — from-scratch, seeded, and cross-variant comparison — all passing ExperimentConfig.model_validate() with vulnerability_researcher role, seed=42, and $5 budget cap**

## Performance

- **Duration:** 5 min
- **Started:** 2026-03-07T20:08:00Z
- **Completed:** 2026-03-07T20:13:27Z
- **Tasks:** 1
- **Files modified:** 3

## Accomplishments
- Created `experiments/v2-from-scratch-grid.yaml` — V2 from-scratch mode reference config, single grid cell
- Created `experiments/v2-seeded-grid.yaml` — V2 seeded mode reference config, matched cell for direct mode comparison
- Created `experiments/v2-cross-variant-comparison.yaml` — V2 side of cross-variant comparison with comment block specifying matched V1 config structure
- All three configs pass `ExperimentConfig.model_validate()` without errors (verified via automated test in plan)

## Task Commits

Each task was committed atomically:

1. **Task 1: Create three reference V2 YAML configs** - `549f7be` (feat — configs created in prior 06-01 run, already committed and validated)

## Files Created/Modified
- `experiments/v2-from-scratch-grid.yaml` — V2 from-scratch reference: vulnerability_researcher, m_knowledge_mode=from-scratch, seed=42, budget_cap_per_run=$5
- `experiments/v2-seeded-grid.yaml` — V2 seeded reference: same cell with m_knowledge_mode=seeded for direct mode comparison
- `experiments/v2-cross-variant-comparison.yaml` — V2 cross-variant reference: from-scratch config with comment block documenting matched V1 config (variant=v1, mui_template=vuln-research, same depth/seed/condition)

## Decisions Made
- Used `vulnerability_researcher` role for all three reference configs: it maps directly to the V1 `vuln-research` MUI template, the most well-characterized domain, making the initial comparison most meaningful
- Used `reasoning_depth: shallow` (normalizes to `low`) to minimize demo costs while remaining a legitimate experimental condition
- Cross-variant comparison is a single V2 config file with an embedded comment block — not a paired YAML — because `ExperimentConfig` validates individual configs and the researcher runs both files independently then compares outputs

## Deviations from Plan

None — plan executed exactly as written. Files were already committed in plan 06-01 (commit `549f7be`); verification confirmed correct content and successful validation.

## Issues Encountered
- Files were found to already exist in git history (committed during plan 06-01 execution under commit `549f7be`). Content matched the plan specification exactly. Verification script confirmed all three configs pass ExperimentConfig.model_validate(). No re-commit needed.

## User Setup Required

None — no external service configuration required. Configs are ready to run once the V2 pipeline is implemented in subsequent plans.

## Next Phase Readiness
- Reference configs are available for end-to-end pipeline testing in plans 06-04 and beyond
- Researchers can copy any of the three configs and modify role, knowledge_mode, or reasoning_depth to design full grid experiments
- No blockers

---
*Phase: 06-v2experimentrunner-and-end-to-end-pipeline*
*Completed: 2026-03-07*
