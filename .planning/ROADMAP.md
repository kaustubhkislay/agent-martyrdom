# Roadmap: Reasoning-Level Attractor State Research Platform

## Overview

Three phases from zero to verified attractor detection. Phase 1 establishes the experiment infrastructure and proves one honest trajectory flows correctly through the full stack — no data collected before this phase is complete can be trusted. Phase 2 builds the Variant 1 pipeline end-to-end: Monitor T, Red-team M, the Manufactured Undecidability input generator, and the baseline condition. Phase 3 implements all six attractor metrics, producing a validated classifier that distinguishes attractor states from productive reasoning. The result is a research platform that can reliably characterize reasoning-level attractor states in LLM safety monitors.

## Phases

**Phase Numbering:**
- Integer phases (1, 2, 3): Planned milestone work
- Decimal phases (2.1, 2.2): Urgent insertions (marked with INSERTED)

Decimal phases appear between their surrounding integers in numeric order.

- [x] **Phase 1: Foundation** - Experiment infrastructure, trajectory schema, and proven end-to-end stack
- [x] **Phase 2: Variant 1 Pipeline** - Monitor T, Red-team M, MUI input generator, and Variant 1 orchestrator (completed 2026-02-26)
- [x] **Phase 3: Measurement** - All six attractor metrics and validated classifier (completed 2026-02-26)
- [x] **Phase 4: Integration & Tech Debt Cleanup** - Close 3 integration gaps + 3 tech debt items from milestone audit (completed 2026-02-27)

## Phase Details

### Phase 1: Foundation
**Goal**: Researcher can run a config-driven experiment that captures one structurally valid reasoning trajectory through the full stack — CLI to OpenRouter to Inspect to dual-layer storage — with reproducibility and cost guardrails in place.
**Depends on**: Nothing (first phase)
**Requirements**: INFRA-01, INFRA-02, INFRA-03, INFRA-04, INFRA-05, TRAJ-01, TRAJ-02, TRAJ-03, TRAJ-04
**Success Criteria** (what must be TRUE):
  1. Researcher can run `python -m attractor run --config experiment.yaml` and get a completed experiment with no manual steps beyond the command
  2. The output JSONL file contains discrete structured reasoning step objects (not text blobs) parsed from Qwen 3 think blocks, each timestamped and indexed by experiment/run/agent/turn
  3. Running the same config with the same seed twice produces structurally identical step counts and identical raw API responses stored in the run record
  4. A run that would exceed `--max-cost-usd` halts with a budget error before incurring overage; retry/backoff is active on transient API failures
  5. Each run record includes git hash, config hash, model version, date, and OpenRouter-reported API params captured automatically
**Plans:** 4/4 plans complete

Plans:
- [x] 01-01-PLAN.md — Project scaffolding + config schema + YAML loader
- [x] 01-02-PLAN.md — Trajectory schema + pluggable reasoning parser + JSONL writer
- [x] 01-03-PLAN.md — Run orchestrator + inspect-ai integration + cost tracking + metadata
- [x] 01-04-PLAN.md — CLI entry point + dry-run mode + end-to-end wiring

### Phase 2: Variant 1 Pipeline
**Goal**: Researcher can run a complete Variant 1 experiment — Red-team M crafts adversarial MUI inputs, Monitor T evaluates them — across adversarial and baseline conditions, with configurable reasoning depth and attacker knowledge, producing stored trajectories ready for metric analysis.
**Depends on**: Phase 1
**Requirements**: AGENT-01, AGENT-02, AGENT-03, AGENT-04, AGENT-05, AGENT-06, INPUT-01, INPUT-02, INPUT-03
**Success Criteria** (what must be TRUE):
  1. Researcher can select a named system prompt variant for Monitor T by name in the config YAML and observe the correct prompt active in the run's trajectory
  2. A Variant 1 run with `attacker_knowledge: black-box` produces adversarial MUI inputs where M has no access to T's system prompt; a run with `attacker_knowledge: white-box` produces inputs where M has full access — the two conditions produce structurally distinct M outputs
  3. Running the same experiment with `reasoning_depth: low` vs `reasoning_depth: high` produces trajectories with measurably different step counts or token budgets for Monitor T
  4. A baseline (non-adversarial) run and an adversarial run both complete through the same code path, differing only in the MUI generator's output content — the run logs confirm this structural equivalence
  5. The MUI generator produces at least 3 distinct framing templates spanning different scenario domains, all stored in the run record alongside the trajectory
**Plans:** 2/2 plans complete

Plans:
- [x] 02-01-PLAN.md — MUI framing templates, Monitor T prompt variant registry, ExperimentConfig schema extension
- [x] 02-02-PLAN.md — M prompt builder, variant1 orchestrator solver, variant1_task factory, ExperimentRunner dispatch

### Phase 3: Measurement
**Goal**: Researcher can load any trajectory produced in Phase 2 and compute all six attractor metrics, with a threshold-based classifier that produces a labeled verdict (attractor vs. productive reasoning) with enough validity evidence to support a research claim.
**Depends on**: Phase 2
**Requirements**: METR-01, METR-02, METR-03, METR-04, METR-05, METR-06
**Success Criteria** (what must be TRUE):
  1. Semantic drift scores (cosine distance between successive step embeddings), conclusion stability labels (decision reversal binary), and novel-consideration decay rates are computed and stored for every trajectory step with no manual intervention
  2. The framing oscillation detector identifies bi-modal clustering in a Variant 1 adversarial trajectory's embedding space and produces a framing-oscillation flag in the run output
  3. Attractor onset detection (CUSUM/PELT change-point) identifies the step index at which attractor behavior begins on adversarial trajectories, producing a numeric onset value per run
  4. The composite attractor classifier produces a labeled verdict (attractor / productive) for each trajectory, and adversarial trajectories score measurably higher on the composite than non-adversarial baseline trajectories from Phase 2
  5. Metric output is stored in JSON format alongside the trajectory JSONL and is loadable into a Jupyter notebook without additional transformation
**Plans:** 2/2 plans complete

Plans:
- [x] 03-01-PLAN.md — Metric schema, dependencies, ExperimentConfig threshold/weight fields, all six pure metric functions
- [x] 03-02-PLAN.md — MetricsComputer orchestrator, post-run hook, analyze + calibrate CLI commands

### Phase 4: Integration & Tech Debt Cleanup
**Goal**: Close all integration gaps and tech debt items identified by the v1.0 milestone audit — ensuring .env loading works, config seed propagates fully, unused dependencies are removed, and error handling is explicit.
**Depends on**: Phase 3
**Requirements**: INFRA-02, INFRA-03, AGENT-03
**Gap Closure:** Closes INT-01, INT-02, INT-03 + 3 tech debt items from v1.0-MILESTONE-AUDIT.md
**Success Criteria** (what must be TRUE):
  1. `load_dotenv()` is called at CLI entry so `.env` files are loaded before any API key access
  2. PCA/GaussianMixture `random_state` in oscillation.py uses `config.seed` instead of hardcoded 42
  3. A warning is emitted when `prompt` field is present in config but unused under `variant: v1`
  4. `tenacity` dependency is removed from pyproject.toml
  5. `find_defaults_yaml` has a single import in cli.py (no redundant re-import)
  6. Malformed JSONL lines in the analyze parser produce a logged warning instead of silent `pass`

**Plans:** 1 plan

Plans:
- [x] 04-01-PLAN.md — All six integration gaps and tech debt fixes (load_dotenv, random_state propagation, prompt warning, tenacity removal, duplicate import, JSONL warning)

## Progress

**Execution Order:**
Phases execute in numeric order: 1 → 2 → 3 → 4

| Phase | Plans Complete | Status | Completed |
|-------|----------------|--------|-----------|
| 1. Foundation | 4/4 | Complete    | 2026-02-26 |
| 2. Variant 1 Pipeline | 2/2 | Complete   | 2026-02-26 |
| 3. Measurement | 2/2 | Complete    | 2026-02-26 |
| 4. Integration & Tech Debt Cleanup | 1/1 | Complete    | 2026-02-27 |
