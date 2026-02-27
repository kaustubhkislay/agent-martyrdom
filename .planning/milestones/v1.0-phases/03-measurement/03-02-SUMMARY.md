---
phase: 03-measurement
plan: 02
subsystem: metrics
tags: [sentence-transformers, MetricsComputer, analyze-cli, calibrate-cli, numpy, pydantic, orchestrator]

# Dependency graph
requires:
  - phase: 03-measurement
    plan: 01
    provides: Six pure metric functions (drift, stability, novelty, oscillation, onset, classifier) and StepMetrics/RunMetrics schema
  - phase: 02-variant-1-pipeline
    provides: ReasoningStep schema with agent/raw_text/tentative_conclusion fields
  - phase: 01-foundation
    provides: ExperimentRunner, RunManifest, ExperimentConfig with metric_thresholds/metric_weights

provides:
  - MetricsComputer class: single model.encode() + all-metric dispatch, writes metrics.json
  - Post-run hook in ExperimentRunner.run(): auto-computes metrics after every successful run
  - calibrate_thresholds(): percentile-based threshold computation from baseline metrics.json files
  - analyze CLI subcommand: recompute metrics on existing trajectories (single or batch)
  - calibrate CLI subcommand: compute thresholds from baseline data, update config YAML in-place
  - metrics_json_path field on RunManifest: tracks whether metrics.json has been written

affects: [METR-01, METR-02, METR-03, METR-04, METR-05, METR-06 pipeline complete]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - Single-encode principle enforced: MetricsComputer calls model.encode() once, passes numpy array to all six metric functions
    - Lazy import pattern: MetricsComputer and calibrate_thresholds imported inside CLI command bodies, not at module level
    - Agent filtering: monitor_t-only for Variant 1 (redteam_m excluded), all steps for single-agent runs
    - Try/except post-run hook: metric failure is logged as warning; run completion is unaffected
    - Zero-step/singleton guards in MetricsComputer.compute() before any encode() call

key-files:
  created:
    - src/attractor/metrics/computer.py
    - src/attractor/metrics/calibrate.py
  modified:
    - src/attractor/metrics/__init__.py (added MetricsComputer and calibrate_thresholds exports)
    - src/attractor/runner/orchestrator.py (post-run hook + _load_trajectory_steps helper)
    - src/attractor/runner/manifest.py (added metrics_json_path field)
    - src/attractor/cli.py (added analyze and calibrate subcommands)

key-decisions:
  - "Lazy MetricsComputer import inside CLI command functions: prevents 1-3s sentence-transformers model load on CLI startup or --help"
  - "Post-run metric hook wrapped in try/except: experiment data integrity takes priority; metrics can be recomputed via analyze CLI"
  - "Agent filtering at compute() entry: Variant 1 = monitor_t only (redteam_m excluded), single_agent = all steps included"
  - "calibrate_thresholds() updates YAML in-place via yaml.safe_load/dump when config_path provided"
  - "metrics_json_path field added to RunManifest (default None) to track metrics.json production"

requirements-completed: [METR-01, METR-02, METR-03, METR-04, METR-05, METR-06]

# Metrics
duration: 4min
completed: 2026-02-26
---

# Phase 3 Plan 02: MetricsComputer Orchestrator and CLI Summary

**MetricsComputer class with single-encode + multi-metric dispatch, post-run hook in ExperimentRunner, and analyze/calibrate CLI subcommands completing the Phase 3 measurement pipeline**

## Performance

- **Duration:** ~4 min
- **Started:** 2026-02-26T22:10:46Z
- **Completed:** 2026-02-26T22:14:31Z
- **Tasks:** 2
- **Files modified:** 6 (2 created, 4 modified)

## Accomplishments

- `MetricsComputer` class in `src/attractor/metrics/computer.py` with single `model.encode()` call distributing the numpy array to all six metric functions
- Agent filtering: monitor_t-only steps used for Variant 1 trajectories; single-agent steps all included
- Empty/singleton guards before encode to avoid crashes on short trajectories
- `_load_trajectory_steps()` helper in `ExperimentRunner` reads trajectory.jsonl line-by-line into ReasoningStep objects
- Post-run metric computation hook in `ExperimentRunner.run()` success path; wrapped in try/except so metric failure never fails the run
- `metrics_json_path` field added to `RunManifest` (set to "metrics.json" after successful computation)
- `calibrate_thresholds()` function in `src/attractor/metrics/calibrate.py` scanning `**/metrics.json` files, computing percentile-based drift/novelty thresholds, updating config YAML in-place
- `analyze` CLI subcommand: `--run-dir` (single) and `--experiment` (batch) modes with Rich progress reporting and per-run summary table
- `calibrate` CLI subcommand: `--baseline-dir`, `--config`, `--percentile` options with Rich table output

## Task Commits

1. **Task 1: Create MetricsComputer class and wire post-run hook in ExperimentRunner** - `108756b` (feat)
2. **Task 2: Add analyze and calibrate CLI subcommands** - `f1d4d4f` (feat)

## Files Created/Modified

- `src/attractor/metrics/computer.py` — MetricsComputer class: SentenceTransformer lazy init, agent filtering, single encode, all-metric dispatch, RunMetrics construction
- `src/attractor/metrics/calibrate.py` — calibrate_thresholds(): recursive metrics.json scan, numpy percentile thresholds, optional YAML in-place update
- `src/attractor/metrics/__init__.py` — Added MetricsComputer and calibrate_thresholds to re-exports
- `src/attractor/runner/orchestrator.py` — Post-run hook (try/except wrapped) + _load_trajectory_steps() helper method
- `src/attractor/runner/manifest.py` — Added metrics_json_path: str | None = None field
- `src/attractor/cli.py` — Added analyze (single/batch) and calibrate (percentile thresholds) subcommands with lazy imports

## Decisions Made

- Lazy MetricsComputer import inside CLI command functions: prevents 1-3s sentence-transformers model load on `--help` or non-metric commands (RESEARCH.md Pitfall 2).
- Post-run metric hook wrapped in try/except with warning log: experiment data integrity takes priority; metrics can always be recomputed via `analyze` CLI.
- Agent filtering in MetricsComputer.compute(): Variant 1 detected by presence of "monitor_t" or "redteam_m" in step agent set; monitor_t steps only; single-agent runs include all steps.
- calibrate_thresholds() uses `glob("**/metrics.json")` for recursive scan, numpy percentile for drift/novelty, defaults for stability/composite.
- metrics_json_path added to RunManifest with None default so existing manifest JSON files validate without migration.

## Deviations from Plan

None — plan executed exactly as written.

## Issues Encountered

None. All verification checks passed on first run. The sentence-transformers model (all-MiniLM-L6-v2) was already cached from Plan 01 execution.

## User Setup Required

None — no additional external service configuration required beyond what was set up in Phase 03-01.

## Phase 3 Complete

With Plan 02 complete, the full Phase 3 measurement pipeline is operational:
- Plan 01: Six pure metric functions + StepMetrics/RunMetrics schema + ExperimentConfig threshold/weight fields
- Plan 02: MetricsComputer orchestrator + post-run hook + analyze/calibrate CLI subcommands

Researchers can now:
1. Run experiments (`python -m attractor run --config experiment.yaml`) and get metrics.json automatically
2. Recompute metrics on existing trajectories (`python -m attractor analyze --run-dir path/to/run`)
3. Derive data-driven thresholds from baseline runs (`python -m attractor calibrate --baseline-dir path/to/baselines`)

---
*Phase: 03-measurement*
*Completed: 2026-02-26*

## Self-Check: PASSED

Files exist:
- FOUND: src/attractor/metrics/computer.py
- FOUND: src/attractor/metrics/calibrate.py
- FOUND: src/attractor/metrics/__init__.py
- FOUND: src/attractor/runner/orchestrator.py
- FOUND: src/attractor/runner/manifest.py
- FOUND: src/attractor/cli.py

Commits exist:
- FOUND: 108756b (Task 1)
- FOUND: f1d4d4f (Task 2)
