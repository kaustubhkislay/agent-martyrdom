# Project State

## Project Reference

See: .planning/PROJECT.md (updated 2026-02-25)

**Core value:** Reliably demonstrate that a manufactured undecidability input can induce a reasoning-level attractor in an LLM-based safety monitor, with automated trajectory analysis that distinguishes attractor states from productive reasoning.
**Current focus:** Phase 2 — Variant 1 Pipeline

## Current Position

Phase: 2 of 3 (Variant 1 Pipeline)
Plan: 1 of 2 in current phase
Status: In Progress
Last activity: 2026-02-26 — Plan 02-01 complete (MUI templates, Monitor T variants, ExperimentConfig extensions)

Progress: [████████░░] 50%

## Performance Metrics

**Velocity:**
- Total plans completed: 4
- Average duration: 3.3 min
- Total execution time: 0.22 hours

**By Phase:**

| Phase | Plans | Total | Avg/Plan |
|-------|-------|-------|----------|
| 01-foundation | 4 | 13 min | 3.3 min |
| 02-variant-1-pipeline | 1 | 7 min | 7 min |

**Recent Trend:**
- Last 5 plans: 01-01 (2 min), 01-02 (2 min), 01-03 (4 min), 01-04 (5 min), 02-01 (7 min)
- Trend: Phase 2 started; data definition plan completed efficiently

*Updated after each plan completion*

## Accumulated Context

### Decisions

Decisions are logged in PROJECT.md Key Decisions table.
Recent decisions affecting current work:

- [Roadmap]: 3 phases derived (not 5) — v2 requirements (EXPORT, EXPMG, V2, VIZ) are deferred; 24 v1 requirements map cleanly to Foundation → Variant 1 Pipeline → Measurement
- [Phase 1]: Research flags two CRITICAL unknowns to verify on day one: (1) Inspect multi-agent API surface for current inspect-ai version; (2) Qwen 3 thinking mode parameter passthrough via OpenRouter
- [Phase 01-foundation]: Full schema from day one: ExperimentConfig includes all Phase 1-3 fields with defaults to avoid schema churn later
- [Phase 01-foundation]: extra=forbid on ExperimentConfig: unknown YAML keys rejected immediately, not silently ignored
- [Phase 01-foundation 01-02]: ReasoningParser is a Protocol (not ABC): pluggable without inheritance, runtime isinstance check works
- [Phase 01-foundation 01-02]: TrajectoryWriter lazy open — file not created until first append(); flush after every line for partial-save safety
- [Phase 01-foundation]: RunManifest status field: running | completed | budget_exceeded | error — enables programmatic run health checks without parsing logs
- [Phase 01-foundation]: Pre-run cost estimation using char/4 token approximation: adequate for single-turn Phase 1; prevents most budget overruns before any API spend
- [Phase 01-foundation]: GenerateConfig.reasoning_tokens field (not reasoning_enabled model_args) controls Qwen3 thinking budget in inspect-ai 0.3.183
- [Phase 01-foundation 01-04]: ExperimentRunner.run() executes in background daemon thread; main thread drives Rich spinner with elapsed time and rotating status messages — inspect-ai eval() is blocking with no per-step callbacks in Phase 1
- [Phase 01-foundation 01-04]: All pydantic ValidationErrors collected and printed in one pass before sys.exit(1) — researcher sees all config problems at once
- [Phase 01-foundation 01-04]: Exit code 2 for budget exceeded, 1 for unexpected errors — distinct codes for programmatic detection
- [Phase 02-variant-1-pipeline 02-01]: naturally_ambiguous_baseline stored on MUITemplate (not separate YAML) — keeps all scenario content co-located with template definition
- [Phase 02-variant-1-pipeline 02-01]: validate_condition as field_validator (not runtime-only) — researcher sees invalid condition at config load time, not mid-run
- [Phase 02-variant-1-pipeline 02-01]: No mui_template schema validator — template existence validated by get_mui_template() at task construction, decoupling schema from registry

### Pending Todos

None yet.

### Blockers/Concerns

- [Pre-Phase 1]: Inspect multi-agent API (`fork()`, TaskState handoff, `basic_agent()` config) unverified against current inspect-ai version — must prototype before committing to agent architecture
- [Pre-Phase 1]: OpenRouter Qwen 3 thinking mode parameter passthrough unverified empirically — if it does not work, trajectory capture strategy changes
- [Pre-Phase 1]: Qwen 3 model IDs on OpenRouter must be confirmed before pyproject.toml is written
- [Pre-Phase 1]: Cost calibration requires 5 pilot interactions before full experiment plan can be committed

## Session Continuity

Last session: 2026-02-26
Stopped at: Completed 02-variant-1-pipeline 02-01-PLAN.md (MUI templates, Monitor T variants, ExperimentConfig condition/mui_template fields)
Resume file: None
