---
phase: 01-foundation
plan: 01
subsystem: infra
tags: [python, uv, pydantic, pyyaml, inspect-ai, click, rich, tenacity]

# Dependency graph
requires: []
provides:
  - Python package attractor 0.1.0 with src/ layout and pyproject.toml
  - ExperimentConfig Pydantic v2 schema with all Phase 1-3 fields and sensible defaults
  - load_config() YAML loader with layered merge (defaults + experiment override) and all-errors-at-once validation
  - find_defaults_yaml() filesystem search helper
  - experiments/defaults.yaml base defaults file
  - All subpackage stubs: config, trajectory, runner, inspect_task
affects:
  - 01-02 (runner builds on ExperimentConfig and load_config)
  - 01-03 (trajectory schema imports ExperimentConfig fields)
  - 01-04 (CLI uses load_config as entry point)

# Tech tracking
tech-stack:
  added:
    - inspect-ai==0.3.183 (LLM eval framework, OpenRouter provider)
    - pydantic>=2.0 (config schema validation)
    - pyyaml>=6.0 (YAML loading)
    - click>=8.0 (CLI framework)
    - rich>=13.0 (terminal progress display)
    - tenacity>=8.0 (retry with backoff)
    - python-dotenv>=1.0 (env var loading)
    - hatchling (build backend)
    - uv (package manager)
  patterns:
    - Pydantic v2 BaseModel with ConfigDict(extra="forbid") for strict schema validation
    - field_validator classmethod for enum and range constraints
    - Layered YAML merge pattern (defaults dict merged with overrides dict)
    - ExperimentConfig.model_validate() for all-errors-at-once semantics
    - src/ layout with per-subpackage __init__.py re-exports

key-files:
  created:
    - pyproject.toml
    - uv.lock
    - src/attractor/__init__.py
    - src/attractor/config/__init__.py
    - src/attractor/config/schema.py
    - src/attractor/config/loader.py
    - src/attractor/trajectory/__init__.py
    - src/attractor/runner/__init__.py
    - src/attractor/inspect_task/__init__.py
    - experiments/defaults.yaml
  modified: []

key-decisions:
  - "Full schema from day one: ExperimentConfig includes all Phase 1-3 fields with defaults to avoid schema churn later"
  - "extra=forbid on ExperimentConfig: unknown YAML keys are rejected immediately, not silently ignored"
  - "All-errors-at-once validation: Pydantic ValidationError collects all field failures so researcher can fix in one pass"
  - "Hatchling build backend: standard for uv-managed projects with src/ layout"

patterns-established:
  - "Pydantic v2 schema pattern: ConfigDict(extra='forbid') + field_validator classmethods for domain constraints"
  - "Layered config pattern: yaml.safe_load defaults + experiment override merged with {**defaults, **overrides}"
  - "uv run for all Python execution to ensure consistent virtualenv usage"

requirements-completed: [INFRA-01, INFRA-02]

# Metrics
duration: 2min
completed: 2026-02-26
---

# Phase 1 Plan 01: Project Scaffold and Config System Summary

**Pydantic v2 ExperimentConfig schema with full Phase 1-3 fields, layered YAML loader, and uv-managed Python package installed with all 7 dependencies (inspect-ai, pydantic, pyyaml, click, rich, tenacity, python-dotenv)**

## Performance

- **Duration:** 2 min
- **Started:** 2026-02-26T05:01:16Z
- **Completed:** 2026-02-26T05:03:52Z
- **Tasks:** 2 of 2
- **Files modified:** 10

## Accomplishments
- Python package `attractor 0.1.0` scaffolded with src/ layout, pyproject.toml, and hatchling build backend
- uv sync installed 79 packages cleanly including inspect-ai 0.3.183 — all imports verified
- ExperimentConfig Pydantic v2 schema with all Phase 1-3 fields, extra=forbid, field validators for enum constraints and value constraints
- load_config() merges defaults.yaml with experiment YAML then validates with all-errors-at-once semantics
- experiments/defaults.yaml with sensible Phase 1 base values; required fields (experiment_name, model, seed, max_cost_usd) have no defaults by design

## Task Commits

Each task was committed atomically:

1. **Task 1: Scaffold Python project with uv and all dependencies** - `88e4953` (feat)
2. **Task 2: Build config schema and YAML loader with layered merge** - `e85dbbc` (feat)

**Plan metadata:** *(to be recorded after final docs commit)*

## Files Created/Modified
- `pyproject.toml` - Project metadata, all 7 dependencies, hatchling build backend, attractor entry point
- `uv.lock` - Locked dependency manifest (79 packages)
- `src/attractor/__init__.py` - Package root with version string
- `src/attractor/config/__init__.py` - Re-exports ExperimentConfig, load_config, find_defaults_yaml
- `src/attractor/config/schema.py` - ExperimentConfig Pydantic v2 model with all fields and validators
- `src/attractor/config/loader.py` - load_config() and find_defaults_yaml() implementation
- `src/attractor/trajectory/__init__.py` - Placeholder for trajectory package
- `src/attractor/runner/__init__.py` - Placeholder for runner package
- `src/attractor/inspect_task/__init__.py` - Placeholder for inspect task package
- `experiments/defaults.yaml` - Base defaults merged with per-experiment YAML files

## Decisions Made
- Full schema from day one: all Phase 2/3 fields (variant, attacker_knowledge, system_prompt_variant, etc.) are in ExperimentConfig with defaults — Phase 1 configs that omit them still validate; avoids schema churn
- extra=forbid on ConfigDict: unknown keys in experiment YAML are rejected immediately rather than silently ignored
- Hatchling as build backend: standard for uv-managed projects per research recommendation
- find_defaults_yaml() searches experiment directory first, then project root experiments/ — local defaults override global

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered
None.

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
- `from attractor.config import ExperimentConfig, load_config` succeeds
- ExperimentConfig validates with all-errors-at-once semantics, rejects unknown fields
- defaults.yaml + experiment YAML merge pattern ready for use in all downstream plans
- Plan 02 (runner/orchestrator) and Plan 03 (trajectory) can import directly from attractor.config

## Self-Check: PASSED

All 11 expected files found. Both task commits (88e4953, e85dbbc) verified in git log.

---
*Phase: 01-foundation*
*Completed: 2026-02-26*
