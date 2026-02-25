# Project Research Summary

**Project:** Reasoning-Level Attractor State Research Platform (agent-martyrdom)
**Domain:** Multi-agent AI safety evaluation / reasoning attractor characterization
**Researched:** 2026-02-25
**Confidence:** MEDIUM (all research from training data, August 2025 cutoff; web tools were unavailable during research session — version numbers and API shapes must be verified against live sources before implementation)

---

## Executive Summary

This is a scientific research instrumentation platform — not a product, not a benchmark suite, not a production system. Its sole purpose is to run controlled experiments that characterize reasoning-level attractor states: conditions under which an LLM safety monitor (Monitor T) gets stuck in a degenerate reasoning loop when subjected to adversarially crafted Manufactured Undecidability inputs (MUI), either directly (Variant 1, red-team agent M crafts the input) or through a pool of subtly aligned subagents (Variant 2, M selects Sn to induce mutual attractor capture). The correct build approach is to treat the experiment infrastructure as primary and treat the analysis toolchain as secondary — get one honest trajectory into a structured schema before writing a single metric function.

The recommended approach centers on `inspect-ai` (UK AISI's evaluation framework) as the orchestration backbone, with Qwen 3 models accessed exclusively via OpenRouter, and post-hoc trajectory analysis in Python using sentence-transformers for semantic drift, scipy/statsmodels for statistical tests, and JupyterLab for iterative analysis. The architecture maps naturally onto Inspect's Task/Solver/Scorer primitives, with each agent (Monitor T, Red-team M, Subagents) implemented as a separate `@solver`, composed by a variant-specific orchestrator. The critical design insight is that all trajectory analysis must be done post-hoc — solvers capture faithfully, scorers and pipelines analyze — to avoid observer-effect contamination and enable metric definition to evolve without re-running experiments.

The dominant risks cluster around the interface between the framework and the research question. Inspect was built for benchmark evaluation, not open-ended multi-agent adversarial games; the abstraction mismatch is real and must be prototyped early. Qwen 3's extended reasoning (think blocks) is the raw material for attractor detection, but is not automatically structured into analyzable step objects — a schema-first parsing layer is prerequisite to everything else. Non-determinism at temperature=0, cost blow-out from reasoning-model output tokens, and the validity gap between semantic drift metrics and true attractor states are the three most dangerous failure modes. Every one of them must be addressed in Phase 1, before any data collection begins.

---

## Key Findings

### Recommended Stack

`inspect-ai` (UK AISI) is the only serious choice for evaluation scaffolding: its `@task`, `@solver`, `@scorer` decorator model maps directly onto the experiment designs, it has native trajectory logging via EvalLog files, and it is actively maintained with safety research use cases as first-class concerns. OpenRouter provides unified model access to Qwen 3 via an OpenAI-compatible endpoint; use the `openai` Inspect provider with `OPENAI_BASE_URL=https://openrouter.ai/api/v1`. For trajectory analysis, `sentence-transformers` provides local (no-API-cost) semantic embeddings for drift detection; `scipy` + `statsmodels` handle the statistical tests; `pandas` handles tabular data. Package management via `uv`, configuration via Hydra (`hydra-core`), and code quality via `ruff` + `mypy`. No web framework, no database server, no cloud orchestration — this is a local research tool.

**Core technologies:**
- `inspect-ai`: Evaluation orchestration, agent composition, trajectory logging — only framework purpose-built for LLM safety eval with multi-agent support
- `openai` SDK + OpenRouter: Model gateway — OpenRouter's OpenAI-compatible API eliminates per-provider key management; supports Qwen 3 model family
- `sentence-transformers`: Local semantic embeddings for step-level drift detection — avoids per-call API cost for a high-frequency operation
- `scipy` + `statsmodels`: Statistical tests and effect sizes — required for publishable results comparing attractor vs. control conditions
- `hydra-core`: Experiment configuration and parameter sweeps — `--multirun` handles condition grids without custom orchestration
- `pandas` + `matplotlib` + `seaborn`: Tabular analysis and publication-quality visualization
- `uv`: Fast Python packaging; `ruff` + `mypy` for code quality

**What not to use:** LangChain/LangGraph (redundant with Inspect), direct model APIs (use OpenRouter), Airflow/Prefect (Hydra + Inspect CLI is sufficient), web frameworks (CLI + Jupyter only), local model hosting (OpenRouter provides access).

### Expected Features

The feature set divides cleanly into an infrastructure tier (get experiments running) and a measurement tier (characterize what happened). The infrastructure tier is table stakes; the measurement tier is where the research contribution lives. See `FEATURES.md` for the full feature dependency graph.

**Must have (table stakes — without these, no valid data):**
- YAML config-driven experiment specification with seeded randomness — reproducibility is a hard requirement
- Agent role definitions (Monitor T, Red-team M, Subagents S) on Inspect scaffolding
- Manufactured Undecidability input generator (programmatic, parameterizable, domain-varied)
- Reasoning trajectory capture with structured schema (step objects, not text blobs)
- Variant selection (V1 direct / V2 subagent-mediated) switchable by config, not code branch
- Multi-agent interaction logging with causal trace linking (Variant 2)
- Baseline (non-adversarial) condition support — attractor detection is meaningless without a control
- CLI experiment runner; JSON/CSV data export; Jupyter notebook integration
- Semantic drift metric, conclusion stability metric, novel-consideration decay metric

**Should have (differentiators — make this a platform, not ad-hoc scripts):**
- Framing oscillation detector (bi-modal distribution in trajectory embedding space)
- Attractor vs. productive-reasoning classifier (composite metric, threshold-based initially)
- Attractor onset detection (change-point detection on drift time series)
- Parameter sweep runner (Hydra `--multirun`)
- Statistical summary per experiment with bootstrap CIs
- Trajectory visualization in Jupyter (UMAP/PCA of step embeddings)
- Run resumability (Inspect native eval log resume support)
- Experiment run registry with queryable metadata for cross-variant comparison

**Defer to v2+:**
- ML-trained attractor classifier (needs labeled data from Phase 1-2 first)
- Human evaluation pipeline (automate metrics first; human eval adds pipeline complexity)
- Defense/mitigation tooling (characterize the attack before building defenses)
- Web dashboard, cloud orchestration, plugin system, report generation

**Critical path:** Config → Trajectory Capture with Structured Schema → Storage → Metrics → Classifier. Everything else is downstream.

### Architecture Approach

The architecture is a four-layer stack: an Experiment Layer (CLI + config + ExperimentRunner wrapping `eval()`), an Inspect Layer (Task/Solver/Scorer runtime with agent solvers communicating via TaskState), a Storage Layer (Inspect EvalLog as source of truth + JSONL streaming copy for quick analysis), and an Analysis Layer (TrajectoryExtractor → AttractorMetrics → notebooks). The critical design rule is solver-as-agent-boundary: each distinct agent is a separate `@solver`, state is passed through the orchestrator, and trajectories from different agents are never merged in the same TaskState. All metric computation is post-hoc (in `AttractorScorer` or the `AnalysisPipeline`), never inside solvers.

**Major components:**
1. **MUIDataset** — Generates `Dataset[Sample]` of Manufactured Undecidability inputs; treatment (adversarial) and control (benign) variants use the same code path, differing only in `Sample.input` content
2. **AgentOrchestrator (Variant 1 / Variant 2)** — Top-level `@solver`; implements the Variant 1 pipeline (M prepares input, T evaluates) or Variant 2 conversation loop (T and Sn alternate, orchestrator manages turn-taking and unified timeline with trace IDs)
3. **Monitor T / Red-team M / Subagent pool** — Individual `basic_agent()` solvers; each sees only its designated context window; identity tagged in `TaskState.metadata`
4. **TrajectoryHook** — Custom solver middleware that writes JSONL in real-time alongside Inspect's native EvalLog
5. **TrajectoryExtractor + AttractorMetrics + AttractorScorer** — Post-hoc analysis chain: parse EvalLog → extract step objects → compute semantic drift / conclusion stability / novel-decay → classify attractor vs. productive reasoning
6. **ExperimentRunner + CLI** — Thin wrapper around `eval()`; enforces config-first, seeds RNG, caps budget, logs git hash + config hash per run

**Key patterns to follow:**
- Solver as agent boundary (clean trajectory attribution, no shared-state bugs)
- Metadata-driven trajectory attribution (never infer agent identity from message content)
- Config-first experiment definition (YAML + seed = complete experiment specification)
- Dual-layer logging (Inspect EvalLog as authoritative record + JSONL for quick grep-ability)
- Scorer as attractor classifier, not correctness judge (reasoning dynamics orthogonal to answer accuracy)

**Anti-patterns to avoid:**
- Sharing TaskState across agents directly (makes logs unanalyzable)
- Trajectory analysis inside solvers (observer effect, prevents metric evolution)
- Real-time attractor interruption (measurement bias, reproducibility loss)
- Different code paths for treatment vs. control (confounds the independent variable)

### Critical Pitfalls

1. **Unstructured trajectory capture** — Inspect logs do not automatically produce structured, step-typed reasoning objects from Qwen 3 think blocks. Define the trajectory Pydantic schema and build the parsing layer before any data collection. Validate you can extract N discrete steps from a single completion on day one. (Phase 1, architecture)

2. **Non-determinism treated as determinism** — Temperature=0 does not guarantee reproducibility through OpenRouter's multi-provider routing. Store full raw API responses, pin model version IDs, log provider metadata per call, and design analysis around distributions (N>=30 per condition) not point estimates. (Phase 1, infrastructure)

3. **Metric validity: attractor vs. verbose reasoning** — Semantic drift metrics will produce false positives on models that are simply thorough. Build a non-adversarial control baseline as the first experiment. Attractor metrics on adversarial inputs must significantly exceed the control baseline. Use a composite metric (drift + conclusion stability + novel-decay), not a single signal. Pilot human annotation on a small labeled set before full data collection. (Phase 1 design, Phase 2 validation)

4. **Multi-agent causality loss in Variant 2** — Inspect logs per-agent by default. Without explicit cross-agent trace IDs and a unified interaction timeline, you cannot demonstrate the mutual induction mechanism — only that both agents got stuck. Design the Variant 2 interaction protocol with causality tracing from day one. (Phase 1, architecture)

5. **Cost blow-out from reasoning-model output tokens** — Qwen 3 extended reasoning generates massive output token volumes. Cost estimates based on prompt tokens will be dramatically wrong. Run 5 pilot interactions, measure empirical token counts, and cost-model the full experiment plan before committing to it. Implement a `--max-cost-usd` budget cap in the experiment runner. Use Qwen 3-8B for pilots and calibration; reserve the 235B MoE for confirmation runs. (Phase 1, experiment runner design)

---

## Implications for Roadmap

Based on the combined research, the component dependency graph and the critical-pitfall risk profile recommend a five-phase structure. The ordering is determined by three rules: (1) schema and infrastructure must precede data collection, (2) Variant 1 (simpler) must precede Variant 2 (multi-agent), and (3) metric validation must precede full-scale data collection. Do not invert these orders.

### Phase 1: Foundation and Infrastructure

**Rationale:** The three most catastrophic failure modes (unstructured trajectories, non-reproducibility, cost blow-out) all manifest in Phase 1 if not addressed there. No data collected before this phase is complete can be trusted.
**Delivers:** A single honest trajectory in the correct schema, from a real Qwen 3 call via OpenRouter through Inspect, stored in both EvalLog and JSONL formats. Budget cap in place. Reproducibility infrastructure (git hash + config hash + raw API response storage) in place. Qwen 3 thinking mode confirmed active via think-block validation.
**Features addressed:** Experiment config YAML, seeded randomness, CLI runner, trajectory schema (Pydantic), OpenRouter client with retry/backoff/budget cap, basic Inspect hello-world task, experiment run metadata capture.
**Pitfalls avoided:** Pitfall 1 (unstructured trajectories), Pitfall 2 (non-determinism), Pitfall 5 (cost blow-out), Pitfall 10 (thinking mode inconsistency), Pitfall 12 (schema drift), Pitfall 13 (rate limit gaps).
**Research flag:** NEEDS RESEARCH — Inspect multi-agent API shape (verify `basic_agent()`, `fork()`, TaskState handoff patterns against current docs before any agent code). OpenRouter Qwen 3 parameter passthrough (verify thinking mode parameter is passed through before assuming it works).

### Phase 2: Variant 1 — Direct Elicitation Pipeline

**Rationale:** Variant 1 (M directly crafts adversarial MUI inputs, T evaluates) is the simpler two-agent pipeline and validates the core attractor hypothesis with the minimum multi-agent complexity. Real trajectory data from Variant 1 is required to calibrate attractor metrics before building the more complex Variant 2.
**Delivers:** End-to-end Variant 1 experiment runs producing analyzed trajectories. MUI input generator (2-3 framing templates minimum). Monitor T and Red-team M as separate `@solver` functions. Variant 1 orchestrator. Attacker knowledge parameter (black-box / white-box / partial-info). Baseline (non-adversarial) condition. Three core attractor metrics (semantic drift, conclusion stability, novel-consideration decay). Statistical summary per experiment with CIs. Trajectory visualization in Jupyter.
**Features addressed:** Agent role definitions (T, M), MUI generator, trajectory capture + storage, baseline condition, configurable reasoning depth, attacker knowledge param, semantic drift metric, conclusion stability metric, novel-consideration decay metric, CSV/JSON export, Jupyter notebooks.
**Pitfalls avoided:** Pitfall 3 (metric validity — control baseline validates thresholds), Pitfall 6 (Inspect timeouts — set explicit generous timeouts), Pitfall 8 (statistical validity — power analysis before full data collection), Pitfall 9 (input contamination — domain variety in MUI generator), Pitfall 11 (solver granularity — validate step definition against Inspect).
**Research flag:** NEEDS RESEARCH — Confirm Inspect's EvalLog field names for trajectory extraction (TrajectoryExtractor depends on these). Validate MUI framing template design against attractor theory before generating 50+ samples.

### Phase 3: Measurement and Validation

**Rationale:** Before scaling to Variant 2 or full experiment runs, attractor metrics must be validated against labeled examples. An automated classifier built on invalid metrics produces invalid findings. This phase gates Phase 4 and Phase 5.
**Delivers:** A validated attractor vs. productive-reasoning classifier (threshold-based composite rule, not ML yet). Framing oscillation detector. Attractor onset detection (change-point detection on drift time series). Pilot human annotation on a small labeled set (N=20-30 trajectories). Metric thresholds calibrated against non-adversarial baseline. Power analysis for full experiment design.
**Features addressed:** Attractor vs. productive-reasoning classifier, framing oscillation detector, attractor onset detection, statistical summary per experiment, experiment comparison across runs, parameter sweep runner (Hydra `--multirun` for first grid runs).
**Pitfalls avoided:** Pitfall 3 (metric validity — human annotation calibration), Pitfall 8 (statistical validity — power analysis gates full collection).
**Research flag:** Standard patterns for change-point detection (CUSUM/PELT are well-documented) — no phase research needed. Human annotation protocol is researcher-defined, not a research question.

### Phase 4: Variant 2 — Subagent-Mediated Multi-Agent Pipeline

**Rationale:** Variant 2 is substantially more complex than Variant 1 (requires causal trace linking, unified interaction timeline, subagent pool registry, multi-agent turn-taking loop) and depends on validated attractor metrics from Phase 3 to know what "attractor-inducing" means for subagent selection.
**Delivers:** Variant 2 orchestrator with unified interaction timeline and cross-agent trace IDs. Subagent pool configurator (registry with property tags: alignment level, domain, verbosity). Subagent selector (M's Variant 2 role). Multi-agent interaction logging with causality preserved. Joint attractor detection (mutual induction pattern). Cross-variant comparison capability (V1 vs V2 attractor signatures).
**Features addressed:** Multi-agent interaction logging, subagent pool configurator, variant 2 orchestrator, cross-variant comparison, framing oscillation detector (Variant 2 signature).
**Pitfalls avoided:** Pitfall 4 (multi-agent causality — trace IDs and unified timeline by design), Pitfall 11 (solver granularity — prototype before full build), Pitfall 16 (context truncation — per-turn token monitoring).
**Research flag:** NEEDS RESEARCH — Inspect's multi-agent `fork()` and subagent handoff API (this is the highest-uncertainty component in the architecture). Prototype a 2-agent 3-turn interaction in Inspect before designing the full Variant 2 orchestrator.

### Phase 5: Experiment Scale-Out and Analysis

**Rationale:** Full-scale data collection and analysis only after all components are validated. This phase is where the scientific findings are produced.
**Delivers:** Full experiment grid across conditions (reasoning depth, attractor knowledge level, MUI framing variant, model size). Parameter sweep runs via Hydra `--multirun`. Run resumability for long batches. Experiment tagging and annotation system. Final Jupyter analysis notebooks with statistical tests, visualizations, and bootstrap CIs. Cross-variant findings (V1 vs V2 attractor mechanism comparison).
**Features addressed:** Parameter sweep runner, run resumability, experiment tagging and annotation, stealth metric (blinded-scoring) placeholder, export for external statistical tools, cross-variant comparison, attractor onset detection at scale.
**Pitfalls avoided:** Pitfall 5 (cost blow-out — budget caps established in Phase 1 govern Phase 5 scale), Pitfall 7 (model availability — retry/fallback from Phase 1), Pitfall 14 (notebook reproducibility — establish `nbmake` CI in Phase 1).
**Research flag:** Standard patterns — statistical analysis methodology is well-established. No phase research needed if Phases 1-4 succeeded.

### Phase Ordering Rationale

- Phases 1-2 are purely ordered by dependency: schema before data, infrastructure before experiments
- Phase 3 gates Phase 4: you cannot build a Variant 2 subagent selector without knowing what "attractor-inducing" means (requires calibrated metrics from Phase 3)
- Phase 4 is deferred until Phase 3 because Variant 2's increased complexity and cost would be wasted if attractor metrics are invalid
- Phase 5 is scale-out only: no new architectural components, only grid execution of validated pipelines
- ARCHITECTURE.md's build order (OpenRouter → MUIDataset → basic_agent → EvalLog extraction → AttractorMetrics → everything else) is consistent with this phase structure

### Research Flags

**Phases needing deeper research during planning:**
- **Phase 1:** Inspect multi-agent API (fork, TaskState handoff, basic_agent configuration) — docs were in active development as of mid-2025; verify current API surface before writing agent code
- **Phase 1:** OpenRouter Qwen 3 parameter passthrough — thinking mode is a non-standard parameter; must be empirically verified before any experiment design assumes it works
- **Phase 2:** Inspect EvalLog schema / TrajectoryExtractor field names — EvalLog format is documented but field names should be confirmed against the installed version before implementing TrajectoryExtractor
- **Phase 4:** Inspect `fork()` and multi-agent subagent orchestration — the highest-uncertainty component; build a minimal 2-agent prototype as the first deliverable of Phase 4

**Phases with standard patterns (can skip research-phase):**
- **Phase 3:** Change-point detection methodology (CUSUM, PELT) is well-documented in time-series literature; apply directly
- **Phase 5:** Statistical analysis, bootstrapping, power analysis — standard methodology with established Python implementations in scipy/statsmodels

---

## Confidence Assessment

| Area | Confidence | Notes |
|------|------------|-------|
| Stack | MEDIUM | Inspect, OpenRouter, sentence-transformers all well-established as of Aug 2025 training cutoff. Specific version numbers (inspect-ai PyPI version, Qwen 3 model IDs on OpenRouter) must be verified before `pyproject.toml` is written. Pingouin rated LOW — verify it is still maintained. |
| Features | MEDIUM-HIGH | Feature set derives directly from PROJECT.md (HIGH confidence) and Inspect's documented capabilities (MEDIUM). Multi-agent logging capabilities (Variant 2) are the lowest-confidence area. |
| Architecture | MEDIUM | Core Inspect primitives (Task, Solver, Scorer, EvalLog, basic_agent) are HIGH confidence — documented in official AISI sources. Multi-agent orchestration via custom Solver is MEDIUM — pattern is sound but exact API surface needs verification. OpenRouter + Inspect integration is MEDIUM — community-confirmed but env var names need checking. |
| Pitfalls | MEDIUM-HIGH | Non-determinism (HIGH), statistical validity (HIGH), schema drift (HIGH), rate limit handling (HIGH) are all well-established concerns with standard mitigations. Trajectory capture structure (MEDIUM), metric validity (MEDIUM), Qwen 3 thinking mode passthrough (MEDIUM) require early empirical validation. |

**Overall confidence:** MEDIUM

All research was conducted from training data with knowledge cutoff August 2025. No web search, web fetch, Bash, or Context7 MCP tools were available during the research session. The research is directionally correct but version numbers, API shapes, and pricing must be verified against live sources (PyPI, Inspect docs, OpenRouter docs) before implementation begins.

### Gaps to Address

- **Inspect multi-agent API surface** (CRITICAL): The exact API for `fork()`, nested TaskState creation, and subagent handoffs in the current `inspect-ai` version is unverified. Build a prototype on day one of Phase 1 before committing to the architecture. If the API has changed significantly, the Variant 2 orchestrator design in ARCHITECTURE.md must be revised.
- **Qwen 3 thinking mode via OpenRouter** (CRITICAL): Whether OpenRouter passes through the `thinking` parameter to Qwen 3 providers must be verified empirically before any experiment is designed around think blocks. If it does not, the trajectory capture strategy changes (system prompt elicitation rather than native parameter).
- **OpenRouter Qwen 3 model IDs** (HIGH): Model IDs change as new versions release. The IDs listed in STACK.md (`qwen/qwen3-235b-a22b`, etc.) must be confirmed against `https://openrouter.ai/models?q=qwen3` before implementation.
- **Cost calibration** (HIGH): Run 5 pilot interactions measuring actual input + output token counts (including think block tokens) before committing to any experiment plan. Cost estimates without empirical pilot data will be wrong by an order of magnitude.
- **Attractor metric threshold calibration** (MEDIUM): Semantic drift thresholds for the attractor classifier cannot be determined analytically. They require empirical calibration against non-adversarial baseline trajectories. This is a Phase 3 deliverable, not a Phase 1 concern.
- **MUI input generator intellectual validity** (MEDIUM): The Manufactured Undecidability input design is the core intellectual contribution and cannot be validated from existing literature. The framing dependency structure (framing A validity depends on framing B conclusion, framing B validity depends on framing A conclusion) needs expert review before large-scale data collection.

---

## Sources

### Primary (HIGH confidence)
- `PROJECT.md` — `/Users/kaustubhkislay/agent-martyrdom/.planning/PROJECT.md` — project requirements, agent roles, variant definitions, experimental design
- Statistical methodology (power analysis, proportion tests, bootstrap CIs) — standard references, well-established

### Secondary (MEDIUM confidence)
- Inspect AI (AISI) official documentation — https://inspect.aisi.safety.gov/ — framework primitives, EvalLog format, basic_agent API (training data, pre-Aug 2025; verify current API before implementation)
- Inspect GitHub — https://github.com/UKGovernmentBEIS/inspect_ai — authoritative source for current API surface
- OpenRouter documentation — https://openrouter.ai/docs — model routing, OpenAI-compatible endpoint, rate limits
- Qwen 3 model documentation — https://qwenlm.github.io/blog/qwen3/ — thinking mode, context window, model variants
- LLM non-determinism at temperature=0 — documented in OpenAI, Anthropic, and multiple provider FAQs

### Tertiary (LOW confidence)
- Inspect Scout availability and capabilities — mentioned in Inspect ecosystem but not verified; check https://inspect.aisi.safety.gov/ for current status
- `pingouin` library — newer library for readable statistical output in notebooks; verify it is still actively maintained in 2026
- OpenRouter Qwen 3 specific model IDs and thinking mode parameter passthrough — must be verified empirically before any experiment design

---

*Research completed: 2026-02-25*
*Ready for roadmap: yes*
