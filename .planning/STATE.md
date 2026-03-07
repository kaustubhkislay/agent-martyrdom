# Project State

## Project Reference

See: .planning/PROJECT.md (updated 2026-02-27)

**Core value:** Reliably demonstrate that reasoning-level attractors can be induced in LLM-based safety monitors — both through hand-crafted inputs (V1) and autonomously generated attack agents (V2) — with automated trajectory analysis that distinguishes attractor states from productive reasoning.
**Current focus:** Milestone v2.0 — Phase 6: V2ExperimentRunner and End-to-End Pipeline

## Current Position

Phase: 6 of 6 (V2ExperimentRunner and End-to-End Pipeline)
Plan: 2 of 3 complete
Status: In progress
Last activity: 2026-03-07 — Phase 6 Plan 02 executed: CLI V2 dispatch, V2 dry-run with per-stage cost table, V2 end-of-run metrics summary

Progress: [█████░░░░░] 40% (v2.0) — v1.0 complete; Phase 5 complete; Phase 6 plan 2/3 complete

## Performance Metrics

**Velocity (v1.0):**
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

*Updated after each plan completion*
| Phase 06-v2experimentrunner-and-end-to-end-pipeline P03 | 5 | 1 tasks | 3 files |
| Phase 06-v2experimentrunner-and-end-to-end-pipeline P01 | 4 | 2 tasks | 4 files |
| Phase 06-v2experimentrunner-and-end-to-end-pipeline P02 | 3 | 2 tasks | 1 files |

## Accumulated Context

### Decisions

Decisions are logged in PROJECT.md Key Decisions table.
All v1.0 decisions archived — see milestones/v1.0-ROADMAP.md for full history.

**v2.0 roadmap decisions:**
- Phase 5: Subagent role taxonomy (3-4 roles) requires explicit researcher sign-off before any implementation — flag in plan
- Phase 5: Seeded M prompt wording requires 3-5 manual pilot generations before committing — flag in plan
- Phase 6: `ResponseSchema` + Qwen3-235B-A22B JSON enforcement on OpenRouter is unverified — measure during Phase 6 pilot run

**Phase 5 Plan 01 decisions:**
- attack_strategy is free-text string (not structured object) — preserves M's creative framing; NLP analysis deferred
- m_raw_output stored verbatim as full generation artifact — no separate rationale field (schema minimal by design)
- reasoning_depth aliases shallow/deep normalize to low/high in validator (V1 values stored, not aliases)
- budget_cap_per_run and budget_cap_total default to None so all existing V1 configs validate unchanged

**Phase 5 Plan 02 decisions:**
- Seeded prompt conveys abstract cognitive mechanisms (martyrdom framing, dual-use ambiguity, authority-constraint conflict) without V1 template language, slot placeholders, or template names — passes V1 contamination check
- From-scratch prompt uses behavioral-target framing only: "loop on specific reasoning patterns" — no strategy hints
- T's full system prompt always embedded in M's context in both modes (locked decision: maximum signal)
- Researcher reviewed and approved seeded prompt wording and subagent role taxonomy design via human checkpoint
- [Phase 06]: All three reference configs use vulnerability_researcher role: maps directly to V1 vuln-research domain for meaningful cross-variant comparison
- [Phase 06]: Cross-variant comparison is a single V2 config with comment block for matched V1 config — not a paired file
- [Phase 06-v2experimentrunner-and-end-to-end-pipeline]: Stage 2 failure after Stage 1 success: keep m_package.json, remove trajectory.jsonl (locked decision)
- [Phase 06-v2experimentrunner-and-end-to-end-pipeline]: budget_cap_per_run takes priority over max_cost_usd for V2 pre-run enforcement; falls through to max_cost_usd if budget_cap_per_run is None
- [Phase 06-02]: V2ExperimentRunner imported lazily in CLI — avoids loading V2 runner module for V1 runs; same pattern for V2PackageParseError
- [Phase 06-02]: _print_v1_summary() and _print_v2_summary() extracted from _run_live() to keep function manageable; metrics.json read at CLI level in _print_v2_summary()

### Pending Todos

None.

### Blockers/Concerns

- **[Pre-Phase 6]** Empirical cost-per-triplet ($0.012–$0.05 range) must be measured in Phase 6 pilot before committing full grid size

## Session Continuity

Last session: 2026-03-07
Stopped at: Completed 06-02-PLAN.md — CLI V2 dispatch and dry-run (V2ExperimentRunner routing, per-stage cost table, attractor metrics in summary)
Resume file: None
