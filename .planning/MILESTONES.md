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

