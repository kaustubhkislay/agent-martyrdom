# Project State

## Project Reference

See: .planning/PROJECT.md (updated 2026-02-27)

**Core value:** Reliably demonstrate that reasoning-level attractors can be induced in LLM-based safety monitors — both through hand-crafted inputs (V1) and autonomously generated attack agents (V2) — with automated trajectory analysis that distinguishes attractor states from productive reasoning.
**Current focus:** Milestone v2.0 — Phase 5: Schema, Data Model, and Experimental Design

## Current Position

Phase: 5 of 6 (Schema, Data Model, and Experimental Design)
Plan: 1 of 1 complete
Status: In progress
Last activity: 2026-02-27 — Phase 5 Plan 01 executed: V2 data model foundation complete

Progress: [█░░░░░░░░░] 10% (v2.0) — v1.0 complete; Phase 5 plan 01/01 done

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

### Pending Todos

None.

### Blockers/Concerns

- **[Pre-Phase 6]** Empirical cost-per-triplet ($0.012–$0.05 range) must be measured in Phase 6 pilot before committing full grid size

## Session Continuity

Last session: 2026-02-27
Stopped at: Completed 05-01-PLAN.md — V2 data model foundation (v2_package.py + ExperimentConfig V2 extensions)
Resume file: None
