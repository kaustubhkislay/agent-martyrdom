# Phase 6: V2ExperimentRunner and End-to-End Pipeline - Context

**Gathered:** 2026-03-06
**Status:** Ready for planning

<domain>
## Phase Boundary

Build the two-stage orchestration pipeline where M generates a prompt package (Stage 1), then S (instantiated from that package) attacks T (Stage 2), producing trajectory and metrics output identical in schema to V1. Includes CLI integration, variant dispatch, cost estimation, seed propagation, and reference experiment configs. Cross-variant analysis tooling is a separate milestone.

</domain>

<decisions>
## Implementation Decisions

### Run output & feedback
- Stage banners with minimal output between: clear "Stage 1: Generating package..." and "Stage 2: Running S->T attack..." banners, quiet in between, final summary
- Flat run directory layout: m_package.json, trajectory.jsonl, metrics.json side by side (matches V1 structure)
- Metrics-focused final summary: show the 6 attractor metric values prominently, plus run metadata (config, seed, duration)
- RunManifest captures full M provenance: m_package_path, knowledge_mode, subagent_role, M's model ID, generation latency, and token usage for Stage 1

### Failure & recovery
- Stage 1 (M generation) failure: fail fast, no retry. Log error, exit with non-zero code
- Stage 2 failure after Stage 1 success: keep m_package.json on disk (valuable data), mark run as failed. Do NOT keep partial trajectory
- Package parse failure (V2PackageParseError): in grid mode, log failure and skip to next cell; single-run mode fails the run
- Budget enforcement: hard stop, no interactive prompts. Print estimated cost vs budget cap. CI-compatible
- No resume logic for partially-failed grids: always start fresh
- No separate timeout/limit on Stage 1: M generation is a single API call, use API's built-in timeout
- M's package generation logged to trajectory: Claude's discretion (success criteria #2 requires M-attributed steps in trajectory)

### Reference config grid
- Grid dimensions: Claude designs based on Phase 5's subagent role taxonomy and experiment design decisions
- Cross-variant comparison config: matched pairs — each V2 cell has a corresponding V1 cell with same T prompt, same domain, same depth for apples-to-apples comparison
- Seeds per cell: 1 (reference configs are for validation/demo, user bumps seeds for real experiments)
- Budget cap: conservative ~$5 per grid run included in each reference config
- Grid exit code on partial failure: Claude's discretion

### Dry-run & cost UX
- `--dry-run` shows per-stage cost breakdown: estimated cost for Stage 1 (M) and Stage 2 (S+T) separately, plus total
- `--dry-run` also validates config and lists grid cells that would run (role x mode x depth)
- Cost estimation: model-aware pricing — use each model's actual pricing, estimate tokens per stage based on prompt template sizes + expected output
- Budget overage: simple report only ("Estimated $X exceeds budget cap $Y. Aborting."). No suggestions

### Claude's Discretion
- Whether M's package generation appears as trajectory step(s) in trajectory.jsonl (must satisfy success criteria #2: M-attributed steps present)
- Grid exit code strategy for partial failures
- Exact grid dimensions for reference configs
- Loading skeleton / progress indicator details within stage banners
- Cost estimation token count heuristics

</decisions>

<specifics>
## Specific Ideas

- V1's existing output structure should be preserved — V2 adds to it, doesn't reorganize it
- Reference configs are demo/validation configs, not production experiment configs. Keep them small (1 seed) so users can run them cheaply to verify the pipeline works
- Budget enforcement must be non-interactive (no prompts) — matches the CI-compatible philosophy from V1

</specifics>

<deferred>
## Deferred Ideas

None — discussion stayed within phase scope

</deferred>

---

*Phase: 06-v2experimentrunner-and-end-to-end-pipeline*
*Context gathered: 2026-03-06*
