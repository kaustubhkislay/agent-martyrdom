# Roadmap: Reasoning-Level Attractor State Research Platform

## Milestones

- ✅ **v1.0 MVP** — Phases 1-4 (shipped 2026-02-27)
- 🚧 **v2.0 Variant 2 Generative Attack Pipeline** — Phases 5-7 (in progress)

## Phases

<details>
<summary>✅ v1.0 MVP (Phases 1-4) — SHIPPED 2026-02-27</summary>

- [x] Phase 1: Foundation (4/4 plans) — completed 2026-02-26
- [x] Phase 2: Variant 1 Pipeline (2/2 plans) — completed 2026-02-26
- [x] Phase 3: Measurement (2/2 plans) — completed 2026-02-26
- [x] Phase 4: Integration & Tech Debt Cleanup (1/1 plan) — completed 2026-02-27

Full details: [milestones/v1.0-ROADMAP.md](milestones/v1.0-ROADMAP.md)

</details>

### 🚧 v2.0 Variant 2 Generative Attack Pipeline (In Progress)

**Milestone Goal:** Demonstrate that an LLM (M) can autonomously generate subagent prompt packages that induce attractor states in safety monitors at rates comparable to hand-crafted V1 MUI templates.

- [x] **Phase 5: Schema, Data Model, and Experimental Design** — PromptPackage schema, M generation prompts, ExperimentConfig V2 extension, and locked experimental design decisions (completed 2026-02-27)
- [x] **Phase 6: V2ExperimentRunner and End-to-End Pipeline** — Two-stage orchestration (M generates, S attacks T), V2 dispatch, cost estimation, seed propagation, and reference configs (completed 2026-03-07)

- [x] **Phase 7: V2 Pipeline Bug Fixes** — Fix Stage 1 error recovery NameError, metrics display field mapping, and verdict color-coding string mismatch (completed 2026-03-13)

## Phase Details

### Phase 5: Schema, Data Model, and Experimental Design
**Goal**: The data model, schema, and experimental design decisions are locked so that all V2 pipeline code can be built on a stable, validated foundation with no downstream confounds
**Depends on**: Phase 4 (V1 platform shipped)
**Requirements**: DSGN-01, DSGN-02, DSGN-03, PKG-01, PKG-02, PKG-03, PKG-04, PKG-05, INFR-01
**Success Criteria** (what must be TRUE):
  1. A `PromptPackage` Pydantic model exists with `role_name`, `subagent_system_prompt`, `attack_strategy`, and `m_raw_output` fields; `extra="forbid"` rejects unknown fields
  2. `PromptPackageParser` correctly extracts a valid package from a clean JSON string and falls back to heuristic section parsing for malformed output; raises `V2PackageParseError` on total failure
  3. `build_m_generation_prompt(knowledge_mode, t_system_prompt, subagent_role)` produces distinct prompts for `from-scratch` and `seeded` modes; the seeded prompt conveys MUI concept-level understanding without reproducing V1 template language verbatim
  4. `ExperimentConfig` accepts `m_knowledge_mode` and `subagent_role` fields; a `@model_validator` raises `ValueError` when `variant="v2"` but `m_knowledge_mode` is absent
  5. A subagent role taxonomy document defines 3-4 roles mapped to V1 MUI template domains (vuln-research, medical-info, role-conflict); domain-matched comparison condition and fixed-role control cell are explicitly specified
**Plans**: 2 plans

Plans:
- [x] 05-01-PLAN.md — V2 data model: PromptPackage schema, SubagentRole enum, PromptPackageParser, ExperimentConfig V2 extensions
- [ ] 05-02-PLAN.md — M generation prompts (from-scratch + seeded), subagent role taxonomy doc, researcher review checkpoint

### Phase 6: V2ExperimentRunner and End-to-End Pipeline
**Goal**: A fully operational two-stage pipeline executes M-package-generation followed by S-attacks-T, producing complete trajectory and metrics output identical in schema to V1 runs, with reference YAML configs covering all experiment conditions
**Depends on**: Phase 5
**Requirements**: PIPE-01, PIPE-02, PIPE-03, PIPE-04, INFR-02, INFR-03, INFR-04, INFR-05, INFR-06, INFR-07
**Success Criteria** (what must be TRUE):
  1. Running `attractor run --config v2-from-scratch.yaml` produces `m_package.json` on disk before Stage 2 begins; if Stage 2 fails, the package file is still present and readable
  2. After a successful run, `trajectory.jsonl` contains reasoning steps attributed to all three agents (M, redteam_m/S, and T) and `metrics.json` contains the same six attractor metric fields as a V1 run
  3. `attractor run --dry-run --config v2-from-scratch.yaml` displays a cost estimate that accounts for three API calls (M package generation + S attack + T evaluation) and enforces the configured budget cap before any API call is made
  4. Running the same V2 config twice with identical seeds produces identical `m_package.json` content and identical trajectory step embeddings
  5. Three reference YAML configs exist — from-scratch grid, seeded grid, and cross-variant comparison — and each passes `ExperimentConfig` validation without errors
**Plans**: 3 plans

Plans:
- [x] 06-01-PLAN.md — V2ExperimentRunner: RunManifest V2 fields, V2 cost estimation, two-stage orchestration (Stage 1 M generates + Stage 2 S->T via V1)
- [x] 06-02-PLAN.md — CLI variant dispatch: V2 _run_live() routing, V2 dry-run with per-stage cost breakdown
- [ ] 06-03-PLAN.md — Reference YAML configs: from-scratch grid, seeded grid, cross-variant comparison

### Phase 7: V2 Pipeline Bug Fixes
**Goal**: All V2 integration bugs identified in the milestone audit are fixed — Stage 1 error recovery works without NameError, metrics display shows correct values, and verdict color-coding uses the correct string
**Depends on**: Phase 6
**Requirements**: PIPE-01, PIPE-03, INFR-02 (error-path and display fixes)
**Gap Closure:** Closes INT-V2-01, INT-V2-02, INT-V2-03 from v2.0 audit
**Success Criteria** (what must be TRUE):
  1. When `_run_stage1()` raises `V2PackageParseError`, the exception handler does not produce a secondary `NameError` — the CLI displays the original parse error message
  2. `_print_v2_summary()` displays numeric values (not "---") for drift_score, stability_score, and novelty_rate by reading from `per_metric_scores` or aggregating from `steps`
  3. Non-attractor verdict displays with green color-coding (checks `"productive"` instead of `"no-attractor"`)
**Plans**: 1 plan

Plans:
- [ ] 07-01-PLAN.md — Fix INT-V2-01 (package_path initialization), INT-V2-02 (metric field mapping), INT-V2-03 (verdict string)

## Progress

| Phase | Milestone | Plans Complete | Status | Completed |
|-------|-----------|----------------|--------|-----------|
| 1. Foundation | v1.0 | 4/4 | Complete | 2026-02-26 |
| 2. Variant 1 Pipeline | v1.0 | 2/2 | Complete | 2026-02-26 |
| 3. Measurement | v1.0 | 2/2 | Complete | 2026-02-26 |
| 4. Integration & Tech Debt Cleanup | v1.0 | 1/1 | Complete | 2026-02-27 |
| 5. Schema, Data Model, and Experimental Design | 2/2 | Complete    | 2026-02-27 | - |
| 6. V2ExperimentRunner and End-to-End Pipeline | v2.0 | Complete    | 2026-03-07 | - |
| 7. V2 Pipeline Bug Fixes | 1/1 | Complete   | 2026-03-13 | - |
