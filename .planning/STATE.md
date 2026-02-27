# Project State

## Project Reference

See: .planning/PROJECT.md (updated 2026-02-25)

**Core value:** Reliably demonstrate that a manufactured undecidability input can induce a reasoning-level attractor in an LLM-based safety monitor, with automated trajectory analysis that distinguishes attractor states from productive reasoning.
**Current focus:** Phase 4 — Integration & Tech Debt Cleanup

## Current Position

Phase: 4 of 4 (Integration & Tech Debt Cleanup)
Plan: 1 of 1 in current phase
Status: Complete
Last activity: 2026-02-27 — Plan 04-01 complete (Six v1.0 audit items resolved: load_dotenv at CLI entry, config.seed to GMM/PCA random_state, prompt unused warning for v1, JSONL parse logging, duplicate imports removed, tenacity removed)

Progress: [██████████] 100%

## Performance Metrics

**Velocity:**
- Total plans completed: 9
- Average duration: 3.4 min
- Total execution time: 0.31 hours

**By Phase:**

| Phase | Plans | Total | Avg/Plan |
|-------|-------|-------|----------|
| 01-foundation | 4 | 13 min | 3.3 min |
| 02-variant-1-pipeline | 2 | 11 min | 5.5 min |
| 03-measurement | 2 | 9 min | 4.5 min |
| 04-integration-tech-debt-cleanup | 1 | 6 min | 6.0 min |

**Recent Trend:**
- Last 5 plans: 02-02 (4 min), 03-01 (5 min), 03-02 (4 min), 04-01 (6 min)
- Trend: Phase 4 complete; all v1.0 audit items resolved in 1 focused plan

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
- [Phase 03-measurement 03-01]: Pure functions design — all six metric functions accept pre-computed numpy arrays; no model loading inside metric modules; MetricsComputer in Plan 02 encodes once and distributes arrays
- [Phase 03-measurement 03-01]: L2-normalized embedding assumption — dot product equals cosine similarity enabling vectorized computation without division
- [Phase 03-measurement 03-01]: GMM stability guards — covariance_type='diag' and reg_covar=1e-3 for short trajectories; PCA to min(2, n_samples-1) dimensions to prevent singular covariance
- [Phase 03-measurement 03-01]: PELT ruptures sentinel filter — [b for b in breakpoints if b < len(signal)] to exclude mandatory len(signal) element; first real change-point is breakpoints[0]
- [Phase 03-measurement 03-01]: Zero-imputation for missing stability — steps without tentative_conclusion contribute 0.0 to stability_normalized (treated as stable), not excluded from denominator
- [Phase 03-measurement 03-01]: Composite normalization contract — drift/2.0, instability_fraction, 1-novelty_rate all guaranteed [0,1] before weighted average
- [Phase 03-measurement 03-02]: Lazy MetricsComputer import inside CLI command functions — prevents 1-3s sentence-transformers model load on CLI startup or --help
- [Phase 03-measurement 03-02]: Post-run metric hook wrapped in try/except — experiment data integrity takes priority; metrics can be recomputed via analyze CLI
- [Phase 03-measurement 03-02]: Agent filtering at compute() entry — Variant 1 = monitor_t only (redteam_m excluded per RESEARCH.md Pitfall 6); single_agent = all steps
- [Phase 04-integration-tech-debt-cleanup 04-01]: load_dotenv() placed in cli() group callback body (not module level) — avoids test-isolation issues from premature .env loading
- [Phase 04-integration-tech-debt-cleanup 04-01]: Prompt unused warning uses ExperimentConfig.model_fields["prompt"].default instead of hardcoded string — stays correct if schema default changes
- [Phase 04-integration-tech-debt-cleanup 04-01]: framing_oscillation() random_state defaults to 42 for backward compatibility — existing direct callers unaffected; config.seed passed at MetricsComputer.compute() call site

### Pending Todos

None yet.

### Blockers/Concerns

- [Pre-Phase 1]: Inspect multi-agent API (`fork()`, TaskState handoff, `basic_agent()` config) unverified against current inspect-ai version — must prototype before committing to agent architecture
- [Pre-Phase 1]: OpenRouter Qwen 3 thinking mode parameter passthrough unverified empirically — if it does not work, trajectory capture strategy changes
- [Pre-Phase 1]: Qwen 3 model IDs on OpenRouter must be confirmed before pyproject.toml is written
- [Pre-Phase 1]: Cost calibration requires 5 pilot interactions before full experiment plan can be committed

## Session Continuity

Last session: 2026-02-27
Stopped at: Completed 04-integration-tech-debt-cleanup 04-01-PLAN.md (Six v1.0 audit items: load_dotenv, config.seed to GMM/PCA, prompt warning, JSONL logging, duplicate imports, tenacity removed)
Resume file: None
