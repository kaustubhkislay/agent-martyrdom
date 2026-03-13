---
phase: 06-v2experimentrunner-and-end-to-end-pipeline
plan: 01
subsystem: runner
tags: [pydantic, inspect-ai, two-stage-pipeline, experiment-runner, cost-estimation, trajectory]

# Dependency graph
requires:
  - phase: 05-schema-data-model-and-experimental-design
    provides: ExperimentConfig V2 fields (m_knowledge_mode, subagent_role, budget_cap_per_run), PromptPackage schema, PromptPackageParser, build_m_generation_prompt, SubagentRole enum
  - phase: 02-variant-1-pipeline
    provides: variant1_orchestrator_solver, ExperimentRunner pattern, TrajectoryWriter, REASONING_DEPTH_TOKENS
provides:
  - V2ExperimentRunner class with full two-stage (Stage 1 M generation + Stage 2 S->T attack) orchestration
  - RunManifest extended with 6 optional V2 fields (m_package_path, knowledge_mode, subagent_role, stage1_latency_sec, stage1_input_tokens, stage1_output_tokens)
  - _estimate_cost_v2() function for triple-API-call pre-run budget estimation
  - m_package.json written before Stage 2 begins (package-first persistence)
  - trajectory.jsonl with three agent labels: redteam_m_v2, redteam_m, monitor_t
affects: [06-02, 06-03, CLI integration, metrics analysis]

# Tech tracking
tech-stack:
  added: [rich.console for stage banners, time.monotonic for stage1_latency_sec measurement]
  patterns:
    - Two-stage inspect-ai eval execution within single runner (Stage 1 then Stage 2)
    - Package-first persistence: m_package.json written to disk before Stage 2 setup
    - Stage 2 failure cleanup: trajectory.jsonl deleted if Stage 2 fails after Stage 1 success
    - Synthetic MUITemplate from PromptPackage for V1 orchestrator compatibility
    - PIPE-01 slot reuse: S's system prompt takes M's slot in variant1_orchestrator_solver

key-files:
  created:
    - src/attractor/runner/v2_orchestrator.py
  modified:
    - src/attractor/runner/manifest.py
    - src/attractor/runner/orchestrator.py
    - src/attractor/runner/__init__.py

key-decisions:
  - "Stage 2 failure after Stage 1 success: keep m_package.json, remove trajectory.jsonl (CONTEXT.md locked decision)"
  - "Seed propagated to all GenerateConfig instances in both stages (INFR-06 reproducibility)"
  - "budget_cap_per_run takes priority over max_cost_usd for V2 budget enforcement"
  - "_make_v2_template() creates synthetic MUITemplate with empty slots so variant1_orchestrator_solver reuse works without modification"
  - "Stage 1 reasoning captured with agent='redteam_m_v2' (distinct from Stage 2 'redteam_m') to prevent attractor metric pollution"

patterns-established:
  - "V2 stage banner pattern: console.print('Stage N: ...') for clear progress indication"
  - "Optional V2 fields on RunManifest default to None for V1 backward compatibility (no schema migrations needed)"
  - "Internal orchestrator helpers (_utcnow, _today, _calculate_cost, _estimate_cost_v2) importable for reuse in v2_orchestrator"

requirements-completed: [INFR-02, INFR-04, INFR-05, INFR-06, PIPE-01, PIPE-02, PIPE-03, PIPE-04]

# Metrics
duration: 4min
completed: 2026-03-07
---

# Phase 6 Plan 01: V2ExperimentRunner Summary

**V2ExperimentRunner with two-stage pipeline (M generates PromptPackage, S attacks T via reused V1 orchestrator), RunManifest V2 fields, and triple-API cost estimation**

## Performance

- **Duration:** 4 min
- **Started:** 2026-03-07T20:11:38Z
- **Completed:** 2026-03-07T20:15:40Z
- **Tasks:** 2 of 2 completed
- **Files modified:** 4

## Accomplishments
- Created `v2_orchestrator.py` (350+ lines) with V2ExperimentRunner implementing complete two-stage run lifecycle: Stage 1 M generation -> m_package.json write -> Stage 2 S->T attack -> trajectory + metrics
- Extended RunManifest with 6 optional V2 fields (all None-safe for V1 backward compatibility, verified against existing pilot run manifests)
- Added `_estimate_cost_v2()` returning per-stage and total cost breakdown for three API calls (M + S + T), using same chars/4 approximation as V1
- All 8 requirements (INFR-02, INFR-04, INFR-05, INFR-06, PIPE-01, PIPE-02, PIPE-03, PIPE-04) addressed by concrete code with locked decisions honored

## Task Commits

Each task was committed atomically:

1. **Task 1: Extend RunManifest with V2 fields and add V2 cost estimation helper** - `549f7be` (feat)
2. **Task 2: Create V2ExperimentRunner with two-stage orchestration** - `2c9322a` (feat)

**Plan metadata:** (docs commit — see below)

## Files Created/Modified
- `src/attractor/runner/v2_orchestrator.py` - V2ExperimentRunner class with two-stage orchestration (Stage 1: M generates PromptPackage; Stage 2: S attacks T via V1 variant1_orchestrator_solver); _make_v2_template() helper for synthetic MUITemplate creation
- `src/attractor/runner/manifest.py` - RunManifest extended with 6 optional V2 metadata fields (m_package_path, knowledge_mode, subagent_role, stage1_latency_sec, stage1_input_tokens, stage1_output_tokens)
- `src/attractor/runner/orchestrator.py` - _estimate_cost_v2() function added for triple-API-call pre-run cost estimation
- `src/attractor/runner/__init__.py` - V2ExperimentRunner added to package exports

## Decisions Made
- Stage 2 failure after Stage 1 success: keep m_package.json, delete trajectory.jsonl — honoring CONTEXT.md locked decision; m_package.json is more valuable (represents M's work); partial trajectory would be misleading
- `budget_cap_per_run` takes priority over `max_cost_usd` for V2 pre-run enforcement; falls through to max_cost_usd if budget_cap_per_run is None
- `_make_v2_template()` uses empty `slots=[]` so variant1_orchestrator_solver's `_build_m_user_content()` generates just the attack_strategy as user content (no slot list to fill)
- Stage 1 reasoning uses `agent="redteam_m_v2"` (not `"redteam_m"`) to prevent M's generation reasoning from being counted in attractor metrics (which measure T's behavior, not M's planning)
- Imported private helpers `_utcnow`, `_today`, `_calculate_cost`, `_estimate_cost_v2` from orchestrator.py; these are module-private by convention, not enforced, and sharing them avoids duplication

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered
None.

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
- V2ExperimentRunner is importable and creates correct run directory structure with V2-populated RunManifest
- m_package.json persistence confirmed working (package-first, before Stage 2)
- Full run() method requires live OpenRouter API to execute (Stage 1 + Stage 2 inspect_eval calls)
- Phase 06-02 can now build CLI integration and end-to-end pilot test harness on top of V2ExperimentRunner

---
*Phase: 06-v2experimentrunner-and-end-to-end-pipeline*
*Completed: 2026-03-07*
