# Reasoning-Level Attractor State Research Platform

## What This Is

A Python-based research platform for investigating reasoning-level attractor states in LLM safety monitors. Built on the Inspect evaluation framework with OpenRouter/Qwen 3, it provides config-driven experiment infrastructure for two attack variants: Variant 1 (Direct Elicitation) where red-team agent M crafts Manufactured Undecidability inputs to trap safety monitor T, and Variant 2 (Generative Attack) where M autonomously generates subagent prompt packages that instantiate subagent S to carry out attractor attacks against T. Six automated attractor metrics with threshold-based composite classification distinguish attractor states from productive reasoning. Both variants share the same trajectory capture, metrics computation, and storage infrastructure.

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

### Validated (v2.0)

- ✓ Red-team agent M generates subagent prompt packages (system prompt + attack strategy) — v2.0
- ✓ Subagent S instantiation from M-generated packages, runs against T via V1 pipeline — v2.0
- ✓ Two M-knowledge conditions: from-scratch (goal + T role only) vs seeded (knows MUI strategy) — v2.0
- ✓ Subagent configuration grid: role × reasoning depth (4 roles mapped to V1 MUI domains) — v2.0
- ✓ V2 experiment runner with two-stage orchestration (M generates → S attacks T) — v2.0
- ✓ V2 CLI dispatch with per-stage cost estimation and dry-run mode — v2.0

### Active

## Current Milestone: v2.1 Analysis Tooling

**Goal:** Add analysis infrastructure — data export, parameter sweep runner, Jupyter notebooks, and cross-variant comparison — to enable systematic experimentation and results interpretation on top of the V1+V2 attack pipeline.

**Target features:**
- Cross-variant comparison analysis (V2 generative vs V1 hand-crafted attractor rate deltas)
- Data export (CSV/JSON) for trajectory metrics and per-run summaries
- Jupyter starter notebooks for analysis and visualization
- Parameter sweep runner for experiment grids (48-cell V2 grid)

### Future

- [ ] Multi-agent interaction logging (joint trajectories)
- [ ] Chain propagation (M→S1→S2) and pool dynamics
- [ ] Adaptive M refinement loop (M observes S outcome, refines package)
- [ ] Multi-S pool (M→[S1,S2,S3]→T)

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

Shipped v2.0 with 5,616 LOC Python across 7 phases (15 plans total: 9 v1.0 + 6 v2.0).
Tech stack: Python 3.11+, inspect-ai 0.3.183, Pydantic v2, Click, Rich, sentence-transformers (all-MiniLM-L6-v2), ruptures, scikit-learn, PyYAML, python-dotenv.

Key technical patterns:
- ExperimentRunner (V1) and V2ExperimentRunner (V2) orchestrate full lifecycle with variant-specific dispatch
- V2 two-stage pipeline: Stage 1 M generates PromptPackage → package-first persistence → Stage 2 S attacks T via V1 orchestrator reuse
- PromptPackageParser with 3-tier fallback (strict JSON → JSON extraction → section-header heuristic)
- Dual-mode M prompt builder: from-scratch (behavioral-target) vs seeded (cognitive-mechanism) framing
- ReasoningParser Protocol with Qwen3ThinkParser implementation for pluggable step extraction
- Pure-function metric architecture: six functions accept numpy arrays, MetricsComputer encodes once and distributes
- L2-normalized embeddings so dot product = cosine similarity for vectorized computation

Next steps: Run pilot V2 experiments to validate pipeline end-to-end, then begin cross-variant analysis comparing V2 generative attacks to V1 hand-crafted MUI templates.

## Constraints

- **Model access:** OpenRouter API with Qwen 3 — all agent backends go through this
- **Framework:** Inspect (AISI) as the evaluation and agent scaffolding layer
- **Language:** Python 3.11+
- **Ethics:** All experiments in sandboxed environments, no connection to production AI systems, defense-first publication per the proposal's responsible disclosure framework
- **Reproducibility:** Seeded randomness, config-driven experiments, full trajectory logging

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
| V2 two-stage pipeline reuses V1 orchestrator for Stage 2 | Avoid reimplementing S→T attack flow; proven trajectory capture | ✓ Good — variant1_orchestrator_solver takes M's system prompt slot; synthetic MUITemplate bridges V1/V2 APIs cleanly |
| Package-first persistence (m_package.json before Stage 2) | M's generation is the valuable artifact; partial trajectory is misleading | ✓ Good — Stage 2 failure keeps package, removes trajectory; INT-V2-01 fix ensures clean error propagation |
| Dual-mode M prompt builder (from-scratch vs seeded) | Isolate effect of MUI strategy knowledge on M's generation quality | ✓ Good — contamination check passed; researcher approved seeded wording; distinct cognitive framing confirmed |
| SubagentRole as str+Enum (4 roles mapped to V1 MUI domains) | JSON-serializable, domain-descriptive, single source of truth | ✓ Good — enum values used consistently across schema, configs, taxonomy doc, and pipeline |
| Three-tier PromptPackageParser fallback | LLM output varies in format; strict parsing loses valid packages | ✓ Good — JSON extraction handles code-fence wrapping; section-header heuristic catches structured non-JSON |
| V2 cost estimation: triple API calls (M + S + T) | V2 runs are 3x V1 cost; budget guard must account for all three | ✓ Good — per-stage breakdown in dry-run; budget_cap_per_run enforced before any API call |
| Lazy V2 imports in CLI | V1 runs should not load V2 modules | ✓ Good — zero overhead for V1 path; V2ExperimentRunner and V2PackageParseError imported only when variant=v2 |

---
*Last updated: 2026-03-13 after v2.1 milestone start*
