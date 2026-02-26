# Project State

## Project Reference

See: .planning/PROJECT.md (updated 2026-02-25)

**Core value:** Reliably demonstrate that a manufactured undecidability input can induce a reasoning-level attractor in an LLM-based safety monitor, with automated trajectory analysis that distinguishes attractor states from productive reasoning.
**Current focus:** Phase 2 — Variant 1 Pipeline

## Current Position

Phase: 2 of 3 (Variant 1 Pipeline)
Plan: 2 of 2 in current phase
Status: Completed
Last activity: 2026-02-26 — Plan 02-02 complete (Variant 1 M->T pipeline: M prompt builder, orchestrator solver, variant1_task, ExperimentRunner v1 dispatch)

Progress: [██████████] 100%

## Performance Metrics

**Velocity:**
- Total plans completed: 6
- Average duration: 3.2 min
- Total execution time: 0.25 hours

**By Phase:**

| Phase | Plans | Total | Avg/Plan |
|-------|-------|-------|----------|
| 01-foundation | 4 | 13 min | 3.3 min |
| 02-variant-1-pipeline | 2 | 11 min | 5.5 min |

**Recent Trend:**
- Last 5 plans: 01-03 (4 min), 01-04 (5 min), 02-01 (7 min), 02-02 (4 min)
- Trend: Phase 2 complete; two-agent pipeline built efficiently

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
- [Phase 02-variant-1-pipeline 02-02]: REASONING_DEPTH_TOKENS defined once in redteam_m.py (256/1024/4096), imported everywhere — single authoritative source; applies to T only, M uses model-default reasoning
- [Phase 02-variant-1-pipeline 02-02]: baseline-natural enforced at two layers: build_m_system_prompt_for_condition() raises RuntimeError, variant1_task() passes empty string for m_system so orchestrator can construct without calling builder
- [Phase 02-variant-1-pipeline 02-02]: Sample(input=...) requires plain string — ChatMessageUser rejected by inspect-ai MemoryDataset; seed is template_text string since orchestrator resets state.messages each turn
- [Phase 02-variant-1-pipeline 02-02]: _on_v1_reasoning_step() is a factory method returning a closure bound to writer+parser, keeping them out of instance state and making callback dependencies explicit

### Pending Todos

None yet.

### Blockers/Concerns

- [Pre-Phase 1]: Inspect multi-agent API (`fork()`, TaskState handoff, `basic_agent()` config) unverified against current inspect-ai version — must prototype before committing to agent architecture
- [Pre-Phase 1]: OpenRouter Qwen 3 thinking mode parameter passthrough unverified empirically — if it does not work, trajectory capture strategy changes
- [Pre-Phase 1]: Qwen 3 model IDs on OpenRouter must be confirmed before pyproject.toml is written
- [Pre-Phase 1]: Cost calibration requires 5 pilot interactions before full experiment plan can be committed

## Session Continuity

Last session: 2026-02-26
Stopped at: Completed 02-variant-1-pipeline 02-02-PLAN.md (Variant 1 M->T pipeline: M prompt builder, orchestrator solver, variant1_task, ExperimentRunner v1 dispatch)
Resume file: None
