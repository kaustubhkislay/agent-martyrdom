---
phase: 01-foundation
plan: 03
subsystem: infra
tags: [python, pydantic, inspect-ai, openrouter, jsonl, orchestrator, cost-tracking]

# Dependency graph
requires:
  - 01-01 (attractor package, ExperimentConfig schema, uv virtualenv)
  - 01-02 (ReasoningStep schema, Qwen3ThinkParser, TrajectoryWriter)
provides:
  - RunManifest Pydantic v2 model with all provenance fields (git_hash, config_hash, model, seed, timestamps, cost, tokens, step_count, status)
  - make_run_id() generates human-readable IDs in {short_model}-seed{seed}-{date}-{sequence:03d} format
  - get_git_hash(), get_config_hash(), get_next_sequence() utility functions
  - capture_trajectory_solver: inspect-ai @solver that captures ContentReasoning blocks post-generation
  - trajectory_capture_task: inspect-ai @task factory for single-prompt trajectory runs
  - ExperimentRunner orchestrating full run lifecycle: setup, eval, trajectory capture, raw response storage, manifest finalization
  - BudgetExceededError with spent/limit attributes for cost cap enforcement
  - Dual-layer storage: EvalLog in inspect_logs/ + trajectory.jsonl + raw_responses.jsonl in run_dir
affects:
  - 01-04 (CLI calls ExperimentRunner.run() as the primary execution path)
  - 02 (Phase 2 multi-agent work builds on ExperimentRunner + RunManifest pattern)

# Tech tracking
tech-stack:
  added: []
  patterns:
    - ExperimentRunner pattern: single class encapsulates all run state, returns RunManifest
    - Dual-layer storage: inspect-ai EvalLog + raw JSONL for both framework-native and custom access
    - Pre-run cost estimation from prompt char count / 4 as token estimate before spending budget
    - Post-run cost extraction from EvalLog.stats.model_usage dict, fallback to known model pricing table
    - Callback-based trajectory capture: on_reasoning_block closure holds writer and step counter
    - Partial data persistence: error/budget-exceeded paths save whatever was captured before re-raising

key-files:
  created:
    - src/attractor/runner/manifest.py
    - src/attractor/runner/orchestrator.py
    - src/attractor/inspect_task/task.py
  modified:
    - src/attractor/runner/__init__.py
    - src/attractor/inspect_task/__init__.py

key-decisions:
  - "RunManifest status field: running | completed | budget_exceeded | error — enables programmatic run health checks without parsing logs"
  - "Pre-run cost estimation using char/4 token approximation: adequate for single-turn Phase 1; prevents most budget overruns before any API spend"
  - "cost_limit not passed to inspect_eval() — instead ExperimentRunner enforces via pre-run estimate and post-run check from EvalLog stats"
  - "Raw responses written post-eval from EvalLog.samples, not during eval — Phase 1 single-turn makes this sufficient; revisit in Phase 2 for multi-turn"
  - "GenerateConfig.reasoning_tokens field (not reasoning_enabled param) is the correct API for controlling Qwen3 thinking budget in inspect-ai 0.3.183"

patterns-established:
  - "Run ID pattern: {short_model}-seed{seed}-{YYYY-MM-DD}-{sequence:03d} — human-readable, sort-stable, avoids filesystem collisions"
  - "Manifest-first pattern: RunManifest written at run start (status=running) and updated at end — always readable even for crashed runs"
  - "Error resilience pattern: try/except around inspect_eval() writes partial manifest and raw_responses before re-raising"

requirements-completed: [INFRA-04, INFRA-05, TRAJ-03]

# Metrics
duration: 4min
completed: 2026-02-26
---

# Phase 1 Plan 03: Run Orchestrator Summary

**inspect-ai ExperimentRunner with RunManifest provenance capture, ContentReasoning trajectory pipeline, dual-layer JSONL storage, and pre/post-run budget enforcement via Qwen3-235B pricing table**

## Performance

- **Duration:** 4 min
- **Started:** 2026-02-26T05:12:16Z
- **Completed:** 2026-02-26T05:17:01Z
- **Tasks:** 2 of 2
- **Files modified:** 5

## Accomplishments

- `RunManifest` Pydantic v2 model with 20+ provenance fields: git_hash (40-char SHA), config_hash (16-char SHA-256 prefix), model/seed/timestamps, full config_snapshot dict, token counts, cost, step_count, and status enum (running|completed|budget_exceeded|error)
- `make_run_id()` produces human-readable IDs ("qwen3-235b-seed42-2026-02-26-001") with provider-prefix stripping, known model name abbreviations, and 3-digit zero-padded sequence numbers
- `capture_trajectory_solver` iterates post-generation messages for `ContentReasoning` blocks and fires a callback; `trajectory_capture_task` packages a prompt into an inspect-ai `Task` with reasoning-enabled `GenerateConfig`
- `ExperimentRunner.run()` orchestrates the full lifecycle: pre-run budget estimate, `inspect_eval()` call, `Qwen3ThinkParser` → `TrajectoryWriter` pipeline, `raw_responses.jsonl` extraction from `EvalLog.samples`, and `RunManifest` finalization
- `BudgetExceededError(spent, limit)` raised for pre-run overestimates and post-run actual overages; both paths persist partial manifest and raw responses before re-raising

## Task Commits

Each task was committed atomically:

1. **Task 1: Create RunManifest model and run ID generator** - `6833e04` (feat)
2. **Task 2: Build inspect-ai task/solver and ExperimentRunner orchestrator** - `88e2035` (feat)

**Plan metadata:** *(to be recorded after final docs commit)*

## Files Created/Modified

- `src/attractor/runner/manifest.py` - RunManifest Pydantic model, make_run_id(), get_git_hash(), get_config_hash(), get_next_sequence()
- `src/attractor/runner/orchestrator.py` - ExperimentRunner class, BudgetExceededError, cost estimation helpers, _write_raw_responses()
- `src/attractor/inspect_task/task.py` - capture_trajectory_solver (@solver), trajectory_capture_task (@task)
- `src/attractor/runner/__init__.py` - Re-exports RunManifest, make_run_id, ExperimentRunner, BudgetExceededError
- `src/attractor/inspect_task/__init__.py` - Re-exports trajectory_capture_task, capture_trajectory_solver

## Decisions Made

- `GenerateConfig.reasoning_tokens` field (not `reasoning_enabled` model_args) is the correct API for controlling Qwen3 thinking budget in inspect-ai 0.3.183 — verified by inspecting `GenerateConfig.model_fields`
- Pre-run cost estimation uses `len(prompt) / 4` as input token estimate (conservative 4 chars/token ratio) and `max_tokens` as worst-case output; prevents most budget overruns before any API spend
- Cost tracking is post-run from `EvalLog.stats.model_usage` dict keyed by model ID; falls back to known Qwen3-235B-A22B pricing ($0.455/1M input, $1.82/1M output) if `usage.total_cost` is None
- `RunManifest.save()` accepts a run directory path and always writes `run_manifest.json` inside it; `RunManifest.load()` accepts either a directory or a file path — consistent with how run directories are passed around

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

None. All inspect-ai imports verified against version 0.3.183 before implementation; `EvalStats` and `EvalSample` are in `inspect_ai.log._log` (not `inspect_ai._eval.eval`), and `ContentReasoning.reasoning` is the field name for the raw reasoning text.

## User Setup Required

None - no external service configuration required for unit-level verification. Full integration requires `OPENROUTER_API_KEY` in `.env`, to be verified in Plan 04 end-to-end test.

## Next Phase Readiness

- `from attractor.runner import RunManifest, ExperimentRunner, BudgetExceededError` succeeds
- `from attractor.inspect_task import trajectory_capture_task, capture_trajectory_solver` succeeds
- `ExperimentRunner(config).setup_run_dir()` creates correct directory structure and initial manifest (verified)
- `RunManifest` round-trips through JSON save/load with all 20+ fields preserved (verified)
- Plan 04 (CLI) can call `ExperimentRunner(config).run()` as the primary execution path
- Full end-to-end (actual API call with OPENROUTER_API_KEY) deferred to Plan 04

## Self-Check: PASSED

All 5 expected files found. Both task commits (6833e04, 88e2035) verified in git log.

---
*Phase: 01-foundation*
*Completed: 2026-02-26*
