# Project State

## Project Reference

See: .planning/PROJECT.md (updated 2026-02-27)

**Core value:** Reliably demonstrate that reasoning-level attractors can be induced in LLM-based safety monitors — both through hand-crafted inputs (V1) and autonomously generated attack agents (V2) — with automated trajectory analysis that distinguishes attractor states from productive reasoning.
**Current focus:** Milestone v2.0 — Phase 7: V2 Pipeline Bug Fixes

## Current Position

Phase: 7 of 7 (V2 Pipeline Bug Fixes)
Plan: 1 of 1 complete
Status: In progress
Last activity: 2026-03-13 — Phase 7 Plan 01 executed: Fixed INT-V2-01/02/03 — package_path scope, per_metric_scores display, productive verdict color coding

Progress: [██████░░░░] 50% (v2.0) — v1.0 complete; Phase 5 complete; Phase 6 complete; Phase 7 plan 1/1 complete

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
| Phase 07-v2-pipeline-bug-fixes P01 | 2 | 2 tasks | 2 files |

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
- [Phase 07-01]: No new decisions — all three INT-V2 bugs fixed as surgical single-location edits with no structural changes

### Pending Todos

None.

### Blockers/Concerns

- **[Pre-Phase 6]** Empirical cost-per-triplet ($0.012–$0.05 range) must be measured in Phase 6 pilot before committing full grid size

## Session Continuity

Last session: 2026-03-13
Stopped at: Completed 07-01-PLAN.md — V2 pipeline bug fixes (INT-V2-01 package_path scope, INT-V2-02 per_metric_scores display, INT-V2-03 productive verdict color)
Resume file: None
