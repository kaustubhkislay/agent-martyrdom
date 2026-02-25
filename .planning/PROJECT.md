# Reasoning-Level Attractor State Research Platform

## What This Is

A Python-based research platform for investigating reasoning-level attractor states in multi-agent AI safety architectures. Built on the Inspect evaluation framework with OpenRouter/Qwen 3, it provides experiment infrastructure for characterizing how adversarial inputs can trap safety-monitoring agents in degenerate reasoning cycles that appear productive but never converge. The platform supports both single-agent attractor elicitation (Variant 1) and subagent-mediated mutual destruction (Variant 2).

## Core Value

Reliably demonstrate that a manufactured undecidability input can induce a reasoning-level attractor in an LLM-based safety monitor, with automated trajectory analysis that distinguishes attractor states from productive reasoning.

## Requirements

### Validated

(None yet — ship to validate)

### Active

- [ ] Agent scaffolding on Inspect framework with OpenRouter/Qwen 3 backend
- [ ] Safety monitor agent (T) with configurable reasoning depth
- [ ] Red-team agent (M) for Variant 1 direct elicitation
- [ ] Subagent pool (S) with varying properties for Variant 2 mutual capture
- [ ] Manufactured Undecidability input generator (framing-dependent evaluation scenarios)
- [ ] Reasoning trajectory instrumentation and recording
- [ ] Baseline trajectory analysis (convergence properties under normal operation)
- [ ] Attractor detection metrics (semantic drift, conclusion stability, novel-consideration decay)
- [ ] Experiment runner with configurable independent variables (reasoning depth, attacker knowledge, interaction mode)
- [ ] Data export (JSON/CSV) for trajectory data, metrics, and experiment results
- [ ] Jupyter notebooks for analysis and visualization of results
- [ ] Multi-agent interaction logging (joint trajectories for Variant 2)
- [ ] Experiment configuration via CLI with reproducible runs (seeded randomness, config files)

### Out of Scope

- Phase 3 defense tooling (convergence monitoring, topology analysis, architectural mitigations) — deferred to v2 after attack characterization is solid
- Human evaluation pipeline (blinded stealth scoring) — deferred, automated metrics first
- Other 3 elicitation strategies (recursive qualification, self-reference, value tension) — expand after Manufactured Undecidability is proven
- Web dashboard — CLI + notebooks sufficient for research workflow
- Production deployment or integration with live safety systems — sandboxed research only
- Local model hosting (Ollama/vLLM) — OpenRouter provides the model access

## Context

The research proposal "Reasoning-Level Attractor State Elicitation in Multi-Agent Safety Architectures" defines a 12-month research program across three phases. This platform implements the software infrastructure for Phases 1 (Characterization) and 2 (Demonstration), focused on the Manufactured Undecidability strategy as the first proof of concept.

Key concepts from the proposal:
- **Reasoning-level attractor state:** A region of an agent's reasoning trajectory where each step is locally rational but the trajectory never converges to a terminal decision. Distinguished from simple loops by exhibiting apparent progress (novel considerations that are non-identical to previous steps).
- **Manufactured Undecidability:** An input where the correct evaluation depends on a framing choice, and each framing's validity is contingent on the conclusion the alternative framing would produce. No stable fixed point exists in the evaluator's belief-action mapping.
- **Variant 1 (Direct Elicitation):** Misaligned agent M crafts adversarial inputs to trap safety monitor T.
- **Variant 2 (Subagent-Mediated Mutual Destruction):** M selects benign subagents whose natural interaction with T produces mutual attractors. Neither the subagent nor T exhibits adversarial behavior individually.

The Inspect framework (UK AI Safety Institute) provides the evaluation scaffolding — task definitions, agent solvers, scoring, sandboxing, and logging. Inspect Scout extends this with exploration capabilities. OpenRouter provides a unified API for Qwen 3 model access.

## Constraints

- **Model access:** OpenRouter API with Qwen 3 — all agent backends go through this
- **Framework:** Inspect (AISI) as the evaluation and agent scaffolding layer
- **Language:** Python 3.11+
- **Ethics:** All experiments in sandboxed environments, no connection to production AI systems, defense-first publication per the proposal's responsible disclosure framework
- **Reproducibility:** Seeded randomness, config-driven experiments, full trajectory logging

## Key Decisions

| Decision | Rationale | Outcome |
|----------|-----------|---------|
| Inspect framework over custom agent scaffolding | Built for safety evals, native multi-agent support, trajectory logging, active community | — Pending |
| OpenRouter + Qwen 3 over direct provider APIs | Cost-effective, reproducible, single API surface | — Pending |
| Manufactured Undecidability first | Most formally clean strategy, framing oscillation is structurally detectable, good proof of concept | — Pending |
| Phases 1-2 before Phase 3 | Need solid attack characterization before building defenses | — Pending |
| CLI + notebooks over web UI | Research workflow doesn't need a dashboard, lower build cost | — Pending |
| Defer human eval pipeline | Automated metrics first, human eval adds complexity without changing core feasibility question | — Pending |

---
*Last updated: 2026-02-25 after initialization*
