# Project State

## Project Reference

See: .planning/PROJECT.md (updated 2026-03-13)

**Core value:** Reliably demonstrate that reasoning-level attractors can be induced in LLM-based safety monitors — both through hand-crafted inputs (V1) and autonomously generated attack agents (V2) — with automated trajectory analysis that distinguishes attractor states from productive reasoning.
**Current focus:** Milestone v2.1 Analysis Tooling — Phase 11 COMPLETE

## Current Position

Phase: 11 of 11 (Jupyter Starter Notebooks) — COMPLETE
Plan: 1 of 1 complete in current phase
Status: Phase 11 Plan 1 Complete — ALL PHASES DONE
Last activity: 2026-03-21 — 11-01-PLAN.md complete (Three Jupyter starter notebooks)

Progress: [██████████] 100% (v2.1 — All phases complete)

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
| 08-parameter-sweep-runner (P01) | 1 | 2 min | 2.0 min |
| 08-parameter-sweep-runner (P02) | 1 | 3 min | 3.0 min |
| 09-data-export (P01) | 1 | 4 min | 4.0 min |
| 10-cross-variant-comparison (P01) | 1 | 3 min | 3.0 min |
| 11-jupyter-starter-notebooks (P01) | 1 | 4 min | 4.0 min |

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
- [Phase 08-parameter-sweep-runner]: SweepConfig uses extra='allow' so arbitrary base config fields pass through to model_extra without re-declaration
- [Phase 08-parameter-sweep-runner]: build_cell_configs() collects ALL validation errors (no fail-fast) so researcher sees full error surface at once
- [Phase 08-parameter-sweep-runner]: pending_cells includes 'running' status — interrupted cells must be re-executed on resume per CONTEXT.md constraint
- [Phase 08-parameter-sweep-runner P02]: run_dir in SweepCellRecord is relative to experiments_dir (project_root/experiments), not project_root
- [Phase 08-parameter-sweep-runner P02]: sweep CLI does not expose --dry-run or --shuffle-seed flags (SWEEP-04 deferred; seed auto-generated and stored in manifest)
- [Phase 09-data-export P01]: RUNS_FIELDNAMES defined as module-level constant (26 cols) — never derived from first data row — for stable schema across V1/V2 mixed experiments
- [Phase 09-data-export P01]: attack_strategy and m_raw_output text fields go in JSON summary only, not CSV (avoid multiline content issues in tabular format)
- [Phase 09-data-export P01]: Microsecond-resolution timestamp in output filenames prevents collision when exporting same experiment multiple times
- [Phase 10-cross-variant-comparison P01]: GroupKey = (reasoning_depth, condition) — not including subagent_role avoids disjoint V1/V2 keyspaces; subagent_role displayed as annotation column only
- [Phase 10-cross-variant-comparison P01]: ROLE_TO_MUI_TEMPLATE defined as module-level named constant encoding SubagentRole-to-V1-MUITemplate mapping (resolves STATE.md blocker)
- [Phase 10-cross-variant-comparison P01]: Re-scoring: composite_score >= threshold exclusively; zero references to verdict field in comparator.py
- [Phase 11-jupyter-starter-notebooks]: pandas and matplotlib NOT added to pyproject.toml — notebook-only deps; researchers install in kernel
- [Phase 11-jupyter-starter-notebooks]: Notebook 02 re-implements groupby directly in pandas (self-contained; VariantComparator returns Rich output not matplotlib-compatible data)
- [Phase 11-jupyter-starter-notebooks]: Notebook 03 uses side-by-side subplots (1 x N) per knowledge_mode — direct comparison in single figure

### Pending Todos

None.

### Blockers/Concerns

- Phase 8: OpenRouter rate limits for Qwen3-235B-A22B cited with LOW confidence — verify `requests-per-minute` limits before finalizing `--inter-cell-delay-sec` default
- Phase 8: OpenRouter rate limits for Qwen3-235B-A22B cited with LOW confidence — verify `requests-per-minute` limits before finalizing `--inter-cell-delay-sec` default

## Session Continuity

Last session: 2026-03-21
Stopped at: Completed 11-01-PLAN.md (Three Jupyter starter notebooks — Phase 11 Plan 1 complete — ALL PHASES COMPLETE)
Resume file: None
