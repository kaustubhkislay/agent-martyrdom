# Project State

## Project Reference

See: .planning/PROJECT.md (updated 2026-03-13)

**Core value:** Reliably demonstrate that reasoning-level attractors can be induced in LLM-based safety monitors — both through hand-crafted inputs (V1) and autonomously generated attack agents (V2) — with automated trajectory analysis that distinguishes attractor states from productive reasoning.
**Current focus:** Milestone v2.1 Analysis Tooling — Phase 8 (Parameter Sweep Runner)

## Current Position

Phase: 8 of 11 (Parameter Sweep Runner)
Plan: — of — in current phase
Status: Ready to plan
Last activity: 2026-03-13 — v2.1 roadmap created; phases 8-11 defined

Progress: [░░░░░░░░░░] 0% (v2.1 — 0/4 phases complete)

## Performance Metrics

**Velocity (v1.0):**
- Total plans completed: 9
- Average duration: 3.4 min
- Total execution time: 0.31 hours

**Velocity (v2.0):**
- Total plans completed: 6
- Timeline: 15 days (2026-02-27 → 2026-03-13)

**By Phase:**

| Phase | Plans | Total | Avg/Plan |
|-------|-------|-------|----------|
| 01-foundation | 4 | 13 min | 3.3 min |
| 02-variant-1-pipeline | 2 | 11 min | 5.5 min |
| 03-measurement | 2 | 9 min | 4.5 min |
| 04-integration-tech-debt-cleanup | 1 | 6 min | 6.0 min |
| 05-schema-data-model | 2 | ~72 min | ~36 min |
| 06-v2experimentrunner | 3 | ~12 min | ~4 min |
| 07-v2-pipeline-bug-fixes | 1 | ~2 min | ~2 min |

## Accumulated Context

### Decisions

Decisions are logged in PROJECT.md Key Decisions table.
All v1.0 decisions archived — see milestones/v1.0-ROADMAP.md for full history.
All v2.0 decisions archived — see milestones/v2.0-ROADMAP.md for full history.

Recent decisions affecting v2.1:
- pandas must NOT appear in core package imports — lazy-import in CLI bodies only; stdlib csv.DictWriter for ExportWriter
- Comparison must re-score from raw `composite_score` — never use stored `verdict` fields (threshold drift confound)
- Two-CSV export schema locked: `runs_{ts}.csv` (scalar fields per run) + `steps_{ts}.csv` (one row per step, run_id FK)
- Use `model_validate` not `model_copy` for sweep grid cell instantiation (reruns cross-field validators)

### Pending Todos

None.

### Blockers/Concerns

- Phase 8: OpenRouter rate limits for Qwen3-235B-A22B cited with LOW confidence — verify `requests-per-minute` limits before finalizing `--inter-cell-delay-sec` default
- Phase 10: SubagentRole-to-MUITemplate mapping exists in docs/subagent-role-taxonomy.md but not yet a source constant — encode as named constant before implementing comparator

## Session Continuity

Last session: 2026-03-13
Stopped at: v2.1 roadmap created; ready to plan Phase 8
Resume file: None
