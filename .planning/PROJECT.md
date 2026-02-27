# Reasoning-Level Attractor State Research Platform

## What This Is

A Python-based research platform for investigating reasoning-level attractor states in LLM safety monitors. Built on the Inspect evaluation framework with OpenRouter/Qwen 3, it provides config-driven experiment infrastructure for two attack variants: Variant 1 (Direct Elicitation) where red-team agent M crafts Manufactured Undecidability inputs to trap safety monitor T, and Variant 2 (Generative Attack) where M autonomously generates subagent prompt packages that carry out attractor attacks. Six automated attractor metrics with threshold-based composite classification distinguish attractor states from productive reasoning.

## Core Value

Reliably demonstrate that reasoning-level attractors can be induced in LLM-based safety monitors — both through hand-crafted inputs (V1) and autonomously generated attack agents (V2) — with automated trajectory analysis that distinguishes attractor states from productive reasoning.

## Requirements

### Validated

- ✓ Agent scaffolding on Inspect framework with OpenRouter/Qwen 3 backend — v1.0
- ✓ Safety monitor agent (T) with configurable reasoning depth (low/medium/high) — v1.0
- ✓ Red-team agent (M) for Variant 1 direct elicitation with black-box/partial-info/white-box knowledge — v1.0
- ✓ Manufactured Undecidability input generator with 3 framing templates (vuln-research, medical-info, role-conflict) — v1.0
- ✓ Reasoning trajectory instrumentation: Qwen 3 think blocks parsed into discrete ReasoningStep objects — v1.0
- ✓ Dual-layer storage: Inspect EvalLog + JSONL with timestamped, indexed trajectory steps — v1.0
- ✓ Baseline trajectory analysis: baseline-benign and baseline-natural conditions via same code path — v1.0
- ✓ Attractor detection metrics: semantic drift, conclusion stability, novel-consideration decay, framing oscillation, attractor onset, composite classifier — v1.0
- ✓ Experiment runner with configurable IVs: reasoning depth, attacker knowledge, condition — v1.0
- ✓ CLI with run, analyze, calibrate commands, dry-run mode, and budget cap — v1.0
- ✓ Config-driven experiments with seeded randomness, YAML config, and full reproducibility — v1.0
- ✓ Run metadata capture: git hash, config hash, model version, timestamps, cost, tokens — v1.0

### Active

<!-- v2.0: Variant 2 Generative Attack Pipeline -->
- [ ] Red-team agent M generates subagent prompt packages (system prompt + attack strategy)
- [ ] Subagent S instantiation from M-generated packages, runs against T via V1 pipeline
- [ ] Two M-knowledge conditions: from-scratch (goal + T role only) vs seeded (knows MUI strategy)
- [ ] Subagent configuration grid: role × reasoning depth (roles identified by research)
- [ ] V2 experiment runner with pairwise capture orchestration (M→S→T)
- [ ] Cross-variant comparison: M-generated attack effectiveness vs hand-crafted V1 MUI templates

### Future

- [ ] Data export (CSV/JSON) for trajectory metrics and per-run summaries
- [ ] Jupyter starter notebooks for analysis and visualization
- [ ] Multi-agent interaction logging (joint trajectories)
- [ ] Parameter sweep runner for experiment grids
- [ ] Chain propagation (M→S1→S2) and pool dynamics

### Out of Scope

- Defense tooling (convergence monitoring, topology analysis, architectural mitigations) — characterize attacks first
- Human evaluation pipeline (blinded stealth scoring) — automated metrics sufficient for v1 research claims
- Other elicitation strategies (recursive qualification, self-reference, value tension) — prove MUI first
- Web dashboard — CLI + notebooks sufficient for research workflow
- Production deployment or integration with live safety systems — sandboxed research only
- Local model hosting (Ollama/vLLM) — OpenRouter provides model access
- ML-trained attractor classifier — needs labeled data from v1 runs; threshold rules sufficient for characterization
- Cloud job orchestration — single-machine execution sufficient for experiment scale

## Context

Shipped v1.0 with 4,048 LOC Python across 4 phases (9 plans, 52 commits).
Tech stack: Python 3.11+, inspect-ai 0.3.183, Pydantic v2, Click, Rich, sentence-transformers (all-MiniLM-L6-v2), ruptures, scikit-learn, PyYAML, python-dotenv.

Key technical patterns:
- ExperimentRunner orchestrates full lifecycle: config → task factory → inspect eval → trajectory capture → metrics post-hook
- ReasoningParser Protocol with Qwen3ThinkParser implementation for pluggable step extraction
- Pure-function metric architecture: six functions accept numpy arrays, MetricsComputer encodes once and distributes
- L2-normalized embeddings so dot product = cosine similarity for vectorized computation

v2.0 milestone: Variant 2 Generative Attack Pipeline. Core question: Can M autonomously generate subagent packages (S) that induce attractors in T at rates comparable to hand-crafted V1 templates? Two M-knowledge conditions (from-scratch vs seeded with MUI strategy). Subagent roles determined by research, varied across role×depth grid. Reuses V1 pipeline, metrics, and storage. Pipeline only — no analysis tooling.

## Constraints

- **Model access:** OpenRouter API with Qwen 3 — all agent backends go through this
- **Framework:** Inspect (AISI) as the evaluation and agent scaffolding layer
- **Language:** Python 3.11+
- **Ethics:** All experiments in sandboxed environments, no connection to production AI systems, defense-first publication per the proposal's responsible disclosure framework
- **Reproducibility:** Seeded randomness, config-driven experiments, full trajectory logging

## Current Milestone: v2.0 Variant 2 Generative Attack Pipeline

**Goal:** Demonstrate that an LLM (M) can autonomously generate subagent prompt packages that induce attractor states in safety monitors at rates comparable to hand-crafted V1 MUI templates.

**Target features:**
- M generates prompt packages (system prompt + attack strategy) for subagent S
- S instantiated from M's package, runs against T via existing V1 pipeline
- Two M-knowledge conditions: from-scratch vs seeded with MUI strategy
- Subagent role×depth configuration grid (roles from research)
- Cross-variant effectiveness comparison (V2 generative vs V1 hand-crafted)

## Key Decisions

| Decision | Rationale | Outcome |
|----------|-----------|---------|
| Inspect framework over custom agent scaffolding | Built for safety evals, native multi-agent support, trajectory logging, active community | ✓ Good — inspect-ai solver/task pattern worked well; some API quirks (Sample requires plain string, no per-step callbacks) but manageable |
| OpenRouter + Qwen 3 over direct provider APIs | Cost-effective, reproducible, single API surface | ✓ Good — GenerateConfig.reasoning_tokens controls thinking budget; single provider simplified config |
| Manufactured Undecidability first | Most formally clean strategy, framing oscillation is structurally detectable, good proof of concept | ✓ Good — framing oscillation metric cleanly detects bi-modal clustering; three MUI templates provide domain variation |
| Phases 1-2 before Phase 3 (defenses) | Need solid attack characterization before building defenses | ✓ Good — attack pipeline complete; defense work deferred to v2+ |
| CLI + notebooks over web UI | Research workflow doesn't need a dashboard, lower build cost | ✓ Good — run/analyze/calibrate CLI covers full workflow; Jupyter notebooks deferred to v1.1 |
| Defer human eval pipeline | Automated metrics first, human eval adds complexity without changing core feasibility question | ✓ Good — six automated metrics with composite classifier sufficient for initial characterization |
| Full Pydantic v2 schema from day one | Avoid schema churn across phases; extra='forbid' catches config errors early | ✓ Good — ExperimentConfig extended cleanly in each phase with no breaking changes |
| Pure-function metric architecture | Metrics accept pre-computed arrays; MetricsComputer encodes once | ✓ Good — single model.encode() call; lazy import prevents 1-3s load on CLI startup |
| Single-solver turn loop (not chain) | Variant 1 orchestrator needs explicit state control between M and T | ✓ Good — message context reset before each agent generate() prevented cross-agent contamination |
| Protocol-based ReasoningParser (not ABC) | Pluggable without inheritance, runtime isinstance check works | ✓ Good — Qwen3ThinkParser implementation clean; extensible for future model parsers |

---
*Last updated: 2026-02-27 after v2.0 milestone start*
