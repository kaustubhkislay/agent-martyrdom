# Milestones

## v1.0 MVP (Shipped: 2026-02-27)

**Phases completed:** 4 phases, 9 plans
**Lines of code:** 4,048 Python (src/)
**Files modified:** 74
**Commits:** 52
**Timeline:** 2 days (2026-02-25 → 2026-02-27)
**Git range:** f093b4e..8fd18ab
**Requirements:** 24/24 satisfied

**Delivered:** A config-driven research platform for characterizing reasoning-level attractor states in LLM safety monitors, with Variant 1 adversarial pipeline, six automated attractor metrics, and threshold-based composite classifier.

**Key accomplishments:**
1. Config-driven experiment infrastructure with Pydantic v2 schema, YAML loader, CLI, and reproducibility guarantees
2. Qwen 3 reasoning trajectory capture with discrete step parsing, structured schema, and dual-layer JSONL+EvalLog storage
3. Variant 1 adversarial pipeline — Red-team M crafts MUI inputs, Monitor T evaluates — across adversarial, baseline-benign, and baseline-natural conditions
4. Six attractor metrics (semantic drift, conclusion stability, novel-consideration decay, framing oscillation, attractor onset, composite classifier) with automated post-run computation
5. MetricsComputer orchestrator with analyze and calibrate CLI subcommands for threshold tuning
6. Full integration pass: load_dotenv, seed propagation, unused-prompt warning, tenacity removal, JSONL logging

---


## v2.0 Variant 2 Generative Attack Pipeline (Shipped: 2026-03-13)

**Phases completed:** 3 phases, 6 plans, ~12 tasks
**Lines of code:** 1,111 V2-specific Python (5,616 total)
**Files modified:** 12 (1,796 insertions, 23 deletions)
**Timeline:** 15 days (2026-02-27 → 2026-03-13)
**Git range:** 996dc5c..6b8b85d
**Requirements:** 19/19 satisfied
**Audit status:** tech_debt (4 minor items, no critical blockers)

**Delivered:** A two-stage generative attack pipeline where LLM M autonomously generates subagent prompt packages (S) that carry out attractor attacks against safety monitor T, with dual knowledge modes (from-scratch vs seeded), CLI dispatch, per-stage cost estimation, and reference experiment configs.

**Key accomplishments:**
1. V2 data model: PromptPackage Pydantic schema with 3-tier parser (strict JSON → JSON extraction → section-header heuristic), SubagentRole enum (4 domain-mapped roles), ExperimentConfig V2 extensions
2. Dual-mode M prompt builder (from-scratch behavioral-target framing + seeded cognitive-mechanism framing) with researcher-approved wording and V1 contamination check
3. V2ExperimentRunner with two-stage orchestration: Stage 1 (M generates PromptPackage) → package-first persistence → Stage 2 (S attacks T via V1 orchestrator reuse)
4. CLI V2 dispatch with per-stage cost estimation (M + S + T), attractor metrics display, dry-run mode, and V2PackageParseError handling
5. Three reference YAML configs for from-scratch grid, seeded grid, and cross-variant comparison experiments
6. Fixed 3 integration bugs from audit: Stage 1 error recovery, metrics display field mapping, verdict color-coding

**Tech debt accepted:**
- `attacker_knowledge` field ignored in V2 configs (V1-only, documented)
- Dead `stage1_latency_sec` local variable in V2ExperimentRunner.run()
- No runtime grid runner for 48-cell experimental grid (deferred to Phase 8)
- Silent `subagent_role` fallback to `general_assistant` when None

---

