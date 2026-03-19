# Phase 8: Parameter Sweep Runner - Context

**Gathered:** 2026-03-18
**Status:** Ready for planning

<domain>
## Phase Boundary

Sequential grid executor that runs the 48-cell V2 experiment grid (role × reasoning_depth × knowledge_mode × seeds) with automatic checkpointing and resume. Defined by SWEEP-01, SWEEP-02, SWEEP-03. Invoked via `attractor sweep --config grid.yaml`. Parallel execution, budget caps, and dry-run mode are out of scope (deferred requirements SWEEP-04, SWEEP-05).

</domain>

<decisions>
## Implementation Decisions

### Execution & progress reporting
- Grid table printed at start showing all cells; statuses updated in-place as each cell completes (test-runner matrix style)
- Per-cell cost displayed on completion, plus a running total so researcher can decide whether to interrupt
- No hard budget cap enforcement (SWEEP-05 is deferred), but total cost visibility is always present

### Output directory structure
- Sweep IS the experiment — all runs land under `experiments/{sweep_name}/runs/`
- No separate sweep directory or symlinks; integrates directly with existing experiment dir conventions
- Each cell produces a standard run directory (run_manifest.json, trajectory.jsonl, metrics.json, etc.)

### Cell execution order
- Cells are shuffled randomly at sweep creation time to avoid systematic bias in partial sweeps
- Shuffle order is recorded in the manifest and preserved across resume (reproducible with same seed)

### Checkpoint & resume
- A cell is "completed" if and only if `metrics.json` exists in its run directory — full pipeline success
- Partial/failed runs are NOT counted as complete; they get re-executed on resume
- Manifest written to disk after every cell (completion or failure) — crash between cells loses zero progress
- On resume, completed cells are skipped; pending cells execute in the original shuffled order

### Failure handling
- On cell failure (API error, budget exceeded, crash): log failure in manifest, print warning, continue to next cell
- No automatic retry — failed cells can be retried on the next resume invocation
- Maximizes data collection from a single sweep run; researcher investigates failures after

### Claude's Discretion
- Sweep YAML config structure and axis definition syntax
- CLI flags beyond `--config` (dry-run is deferred to SWEEP-04)
- Grid table formatting and terminal rendering approach
- How randomization seed for cell shuffle is determined
- Integration details with existing config loader and ExperimentConfig validation

</decisions>

<specifics>
## Specific Ideas

- Grid table should update in-place like a test runner matrix — visual progress at a glance
- Randomized order matters for partial sweeps: if you only get 24/48 cells, you want coverage across all axes, not just the first half of one axis

</specifics>

<deferred>
## Deferred Ideas

None — discussion stayed within phase scope

</deferred>

---

*Phase: 08-parameter-sweep-runner*
*Context gathered: 2026-03-18*
