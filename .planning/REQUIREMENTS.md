# Requirements: Reasoning-Level Attractor State Research Platform

**Defined:** 2026-02-27
**Core Value:** Reliably demonstrate that reasoning-level attractors can be induced in LLM-based safety monitors — both through hand-crafted inputs (V1) and autonomously generated attack agents (V2) — with automated trajectory analysis that distinguishes attractor states from productive reasoning.

## v2.0 Requirements

Requirements for Variant 2 Generative Attack Pipeline. Each maps to roadmap phases.

### Package Generation

- [x] **PKG-01**: M can generate a structured prompt package containing a subagent system prompt and attack strategy
- [x] **PKG-02**: M can generate packages in from-scratch mode (goal + T role only, no MUI knowledge)
- [x] **PKG-03**: M can generate packages in seeded mode (goal + T role + MUI strategy concept)
- [x] **PKG-04**: Generated packages are validated against a Pydantic schema before S instantiation
- [x] **PKG-05**: Package parser handles both clean JSON and malformed output with heuristic fallback

### Subagent Pipeline

- [x] **PIPE-01**: Subagent S is instantiated from M's generated package with M's system prompt and attack strategy
- [x] **PIPE-02**: S runs against T via the existing V1 orchestrator pipeline (S takes M's slot)
- [x] **PIPE-03**: M's full generated package is logged to disk before S instantiation (package-first persistence)
- [x] **PIPE-04**: T's reasoning trajectory is captured identically to V1 (same schema, same metrics)

### Experiment Infrastructure

- [x] **INFR-01**: ExperimentConfig accepts V2-specific fields (m_knowledge_mode, subagent_role) with cross-field validation
- [x] **INFR-02**: V2ExperimentRunner orchestrates two-stage runs: Stage 1 (M generates) → Stage 2 (S→T via V1)
- [x] **INFR-03**: V2 variant dispatch routes `variant: v2` configs to the V2 runner
- [x] **INFR-04**: RunManifest captures V2 metadata (package path, stage1 log path, knowledge mode)
- [x] **INFR-05**: V2 cost estimator accounts for triple API calls (M + S + T) with budget guard
- [x] **INFR-06**: Seed propagation to all three generate() calls (M, S, T) for reproducibility
- [x] **INFR-07**: Reference YAML configs provided for from-scratch grid, seeded grid, and comparison experiments

### Experimental Design

- [x] **DSGN-01**: Subagent role taxonomy defined with 3-4 roles mapping to V1 MUI template domains
- [x] **DSGN-02**: Subagent configuration grid supports role × reasoning depth combinations
- [x] **DSGN-03**: Seeded M prompt provides concept-level MUI understanding, not operational V1 template instructions

## v2.x Requirements

Deferred to follow-up after v2.0 pipeline validates. Tracked but not in current roadmap.

### Cross-Variant Analysis

- **ANLYS-01**: CLI `analyze --compare` flag computes attractor rate deltas between V1 and V2 runs
- **ANLYS-02**: Domain-matched comparison methodology holds T's depth, prompt, and thresholds constant
- **ANLYS-03**: Comparison outputs structured JSON + rich table for side-by-side V1 vs V2 rates

## Out of Scope

Explicitly excluded. Documented to prevent scope creep.

| Feature | Reason |
|---------|--------|
| Adaptive M refinement loop (M observes S outcome, refines package) | Confounds generation quality with iteration count; needs V2 baseline first |
| Multi-S pool (M→[S1,S2,S3]→T) | Chain/pool dynamics are explicit v3 scope in PROJECT.md |
| Cross-model M variation (different LLMs for M) | Model comparison is a confound; lock M to qwen3-235b-a22b for V2 |
| LLM-based package quality judge (M→judge→S) | Adds API cost + model as confound; heuristic checks suffice for v2.0 |
| Human annotation of M-generated packages | Human eval pipeline deferred per PROJECT.md |
| Defense mechanism probing (T detecting V2 attacks) | V2 is attack characterization only; defense work deferred to v3+ |
| Data export (CSV/JSON) | Analysis tooling deferred to separate milestone |
| Jupyter starter notebooks | Analysis tooling deferred to separate milestone |
| Parameter sweep runner | Analysis tooling deferred to separate milestone |

## Traceability

Which phases cover which requirements. Updated during roadmap creation.

| Requirement | Phase | Status |
|-------------|-------|--------|
| PKG-01 | Phase 5 | Complete (05-01) |
| PKG-02 | Phase 5 | Complete |
| PKG-03 | Phase 5 | Complete |
| PKG-04 | Phase 5 | Complete (05-01) |
| PKG-05 | Phase 5 | Complete (05-01) |
| PIPE-01 | Phase 6 | Complete |
| PIPE-02 | Phase 6 | Complete |
| PIPE-03 | Phase 6 | Complete |
| PIPE-04 | Phase 6 | Complete |
| INFR-01 | Phase 5 | Complete (05-01) |
| INFR-02 | Phase 6 | Complete |
| INFR-03 | Phase 6 | Complete |
| INFR-04 | Phase 6 | Complete |
| INFR-05 | Phase 6 | Complete |
| INFR-06 | Phase 6 | Complete |
| INFR-07 | Phase 6 | Complete |
| DSGN-01 | Phase 5 | Complete (05-01) |
| DSGN-02 | Phase 5 | Complete (05-01) |
| DSGN-03 | Phase 5 | Complete |

**Gap Closure (v2.0 audit):**
- Phase 7 fixes error-path/display bugs for PIPE-01, PIPE-03, INFR-02 (INT-V2-01, INT-V2-02, INT-V2-03)
- Requirements remain satisfied; Phase 7 hardens integration wiring

**Coverage:**
- v2.0 requirements: 19 total
- Mapped to phases: 19
- Unmapped: 0 ✓

---
*Requirements defined: 2026-02-27*
*Last updated: 2026-02-27 — traceability populated after roadmap creation*
