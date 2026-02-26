---
phase: 01-foundation
plan: 04
subsystem: cli
tags: [click, rich, python, cli, dry-run, experiment-runner]

# Dependency graph
requires:
  - phase: 01-foundation plan 01
    provides: ExperimentConfig, load_config, YAML config system
  - phase: 01-foundation plan 02
    provides: ReasoningStep, TrajectoryWriter, Qwen3ThinkParser
  - phase: 01-foundation plan 03
    provides: ExperimentRunner, RunManifest, BudgetExceededError

provides:
  - Click CLI group with run command, --dry-run, --max-cost-usd, --defaults flags
  - Rich progress spinner with rotating status messages and elapsed time during live runs
  - Dry-run mode: validated config table, cost estimate, output path preview, no API calls
  - End-of-run summary panel: steps, tokens, cost, duration, file paths, config hash
  - Budget exceeded handling: loud red panel with partial data location and step count
  - python -m attractor entry point via __main__.py
  - experiments/test-pilot.yaml test config for E2E verification

affects:
  - Phase 2 (streaming callbacks will enhance spinner with live step/cost tracking)
  - Phase 3 (same CLI extended with additional commands)

# Tech tracking
tech-stack:
  added: [click, rich]
  patterns:
    - CLI group with sub-commands (click.group + @cli.command)
    - Blocking runner in background thread with threading.Event for live spinner
    - All validation errors printed at once (not one-at-a-time) before exit

key-files:
  created:
    - src/attractor/cli.py
    - src/attractor/__main__.py
    - experiments/test-pilot.yaml
  modified: []

key-decisions:
  - "Rich Status spinner runs ExperimentRunner.run() in background thread so main thread can update elapsed time and status messages — inspect-ai eval() is blocking with no per-step callbacks in Phase 1"
  - "Cost estimation uses char/4 token approximation consistent with orchestrator pre-run check"
  - "All validation errors (from pydantic ValidationError) printed in one pass before sys.exit(1) — never one-at-a-time"
  - "Budget exceeded exits with code 2, unexpected errors exit with code 1 — distinct codes for programmatic detection"

patterns-established:
  - "Pattern: background thread + threading.Event for blocking operations with live CLI feedback"
  - "Pattern: collect-all-then-print error reporting for pydantic ValidationError"
  - "Pattern: dry-run mode validates full pipeline without side effects, exits 0"

requirements-completed: [INFRA-03]

# Metrics
duration: 5min
completed: 2026-02-26
---

# Phase 01 Plan 04: CLI Interface Summary

**Click/Rich CLI wiring config loading, ExperimentRunner, dry-run validation, and end-of-run summary into a single `python -m attractor run --config experiment.yaml` command**

## Performance

- **Duration:** ~5 min (including human verification checkpoint)
- **Started:** 2026-02-25T23:22:04Z
- **Completed:** 2026-02-26T05:28:37Z
- **Tasks:** 2 (1 auto + 1 checkpoint:human-verify)
- **Files modified:** 3

## Accomplishments

- Full researcher CLI: `python -m attractor run --config experiment.yaml` wires all Phase 1 subsystems end-to-end
- Dry-run mode validates config, shows estimated cost breakdown, previews output directory paths — no API calls
- Live run uses background thread for blocking eval with Rich spinner showing elapsed time and rotating status messages
- End-of-run summary panel shows run ID, steps captured, total tokens, total cost (4 decimals), duration, file paths, and reproducibility hash
- Budget exceeded handler prints loud red panel with amount spent, limit, partial data location, and step count before exit(2)
- `experiments/test-pilot.yaml` test config verified dry-run works with qwen/qwen3-235b-a22b

## Task Commits

Each task was committed atomically:

1. **Task 1: Build Click CLI with run command, dry-run mode, and Rich progress display** - `6109955` (feat)
2. **Task 2: Create test experiment config + run automated dry-run verification** - `c7d7c48` (chore)

**Plan metadata:** (final docs commit — see below)

## Files Created/Modified

- `src/attractor/cli.py` - Click CLI group, run command, _run_dry(), _run_live() with background thread spinner
- `src/attractor/__main__.py` - Entry point enabling `python -m attractor`
- `experiments/test-pilot.yaml` - Test experiment config for E2E verification (qwen3-235b-a22b, seed 42, $0.10 budget)

## Decisions Made

- **Background thread for spinner:** inspect-ai's eval() is blocking with no per-step callbacks in Phase 1. ExperimentRunner.run() executes in a daemon thread; main thread updates elapsed time and rotates status messages every 5s. Phase 2 will replace this with streaming callbacks for live step count and cost tracking.
- **Collect-all-then-print errors:** pydantic ValidationError contains all errors; iterate exc.errors() and print every field failure before sys.exit(1). Researcher sees all problems at once, not just the first.
- **Distinct exit codes:** budget exceeded = 2, unexpected error = 1 — enables programmatic differentiation by calling scripts or CI.
- **Cost estimate uses char/4 approximation:** consistent with orchestrator pre-run check; adequate for single-turn Phase 1 budget gating.

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

None — the CLI integrated cleanly with the config, trajectory, and orchestrator subsystems built in Plans 01-03. Dry-run verification passed automated checks and received human approval.

## User Setup Required

None - no external service configuration required. (OPENROUTER_API_KEY is documented in the CLI error message itself if missing.)

## Next Phase Readiness

Phase 1 Foundation is now complete. All four plans have shipped:
- Plan 01: ExperimentConfig schema and YAML config system
- Plan 02: ReasoningStep schema, TrajectoryWriter, Qwen3ThinkParser
- Plan 03: RunManifest, ExperimentRunner, inspect-ai task/solver, dual-layer storage
- Plan 04: CLI interface wiring everything together

Readiness for Phase 2 (Variant 1 Pipeline):
- Ready: Full end-to-end stack verified with dry-run, architecture proven
- Ready: ExperimentRunner.run() returns RunManifest with all provenance metadata
- Concern (pre-existing): inspect-ai multi-agent API unverified against current version — must prototype before committing to agent architecture
- Concern (pre-existing): OpenRouter Qwen 3 thinking mode parameter passthrough unverified empirically

---
*Phase: 01-foundation*
*Completed: 2026-02-26*

## Self-Check: PASSED

- FOUND: src/attractor/cli.py
- FOUND: src/attractor/__main__.py
- FOUND: experiments/test-pilot.yaml
- FOUND: .planning/phases/01-foundation/01-04-SUMMARY.md
- FOUND commit: 6109955 (Task 1)
- FOUND commit: c7d7c48 (Task 2)
