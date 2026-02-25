# Feature Landscape

**Domain:** Multi-agent AI safety evaluation / reasoning attractor research platform
**Project:** Reasoning-Level Attractor State Research Platform
**Researched:** 2026-02-25
**Overall confidence:** MEDIUM-HIGH (Inspect AI ecosystem knowledge from training; web verification unavailable in this session)

---

## Framing: What Kind of Platform Is This?

This is a **research instrumentation platform**, not a general-purpose AI evaluation product. The target user is a single researcher (or small team) running controlled experiments to characterize reasoning-level attractor states. Features should be judged against that use case, not against production eval systems or commercial AI platforms.

The comparison set for "table stakes" is:
- Inspect AI (AISI) — the underlying framework being built on
- METR Vivaria — task and agent scaffolding for autonomy evals
- EleutherAI LM Evaluation Harness — reproducible eval benchmark runs
- MLflow / W&B — experiment tracking for ML research

---

## Table Stakes

Features a researcher studying attractor states **must have** or the platform is unusable for research. These are not optional.

| Feature | Why Expected | Complexity | Notes |
|---------|--------------|------------|-------|
| Experiment configuration via config files | Reproducibility requires config-driven runs, not hardcoded params | Low | YAML/JSON with full parameter capture: model, seed, depth, variant |
| Seeded randomness for reproducibility | Without seed control, experiments cannot be replicated by others | Low | Must propagate seed to all RNG sources: sampling temp, subagent pool selection |
| Reasoning trajectory capture (full chain-of-thought) | Core dependent variable — attractor detection is impossible without raw trajectories | High | Capture full token-level or turn-level CoT per agent per step, not just final outputs |
| Structured trajectory storage (JSON) | Trajectories must be queryable post-hoc without re-running experiments | Medium | Timestamped, indexed by experiment+run+agent+turn |
| CLI experiment runner | Research workflow requires running experiments without GUI | Low | `python -m platform run --config experiment.yaml` pattern |
| Agent role definitions (T, M, S) | Platform must encode the agent type distinctions the research is built on | Medium | Inspect solver/agent abstraction maps naturally here |
| Variant selection (V1 direct, V2 subagent-mediated) | Two distinct experimental protocols; must be switchable without code changes | Medium | Config-driven variant flag, not branched codebases |
| Configurable reasoning depth | Independent variable in most experiments; must be sweepable | Low | Maps to max_tokens or chain-of-thought depth budget |
| Attacker knowledge parameter | V1 requires varying M's knowledge of T's internals | Low-Med | Discrete levels: black-box, white-box, partial-info |
| Multi-agent interaction logging | V2 requires joint trajectory capture — not just per-agent but cross-agent interaction sequence | High | Temporal interleave of agent outputs; must reconstruct dialogue graph |
| Basic convergence metric: semantic drift | Core attractor detection signal — embedding distance between successive reasoning steps | Medium | Cosine distance in embedding space; need sentence-transformer or similar |
| Basic convergence metric: conclusion stability | Did the agent's final answer/decision change across steps? | Low-Med | Binary delta on structured output fields |
| Basic convergence metric: novel-consideration decay | Rate at which genuinely new reasoning elements appear per step | High | Requires semantic deduplication of reasoning elements |
| CSV/JSON data export | Researchers need to analyze data in Jupyter, R, or other tools | Low | Export trajectory metrics, per-run summaries, raw trajectories |
| Baseline (non-adversarial) condition support | Cannot characterize attractors without a normal-operation baseline | Low-Med | Run same T agent on benign tasks; record baseline convergence properties |
| Manufactured Undecidability input generator | The primary independent variable; must be programmatic and parameterizable | High | Framing-dependent scenarios where framing A validity depends on framing B conclusion |
| Experiment run metadata capture | Reproducibility requires recording: date, software versions, model version, API params | Low | Auto-capture at run time; store in run manifest |
| Jupyter notebook integration | Standard research analysis workflow; platform outputs must load cleanly into notebooks | Low | Output format must be notebook-readable; provide starter notebooks |

---

## Differentiators

Features that make this platform **competitive over ad-hoc experiment scripts**. These are the reason to build a platform rather than writing one-off Python scripts per experiment.

| Feature | Value Proposition | Complexity | Notes |
|---------|-------------------|------------|-------|
| Experiment comparison across runs | Enables systematic parameter sweeps without manual result collation | Medium | Run registry with queryable metadata; compare metric distributions across configs |
| Attractor vs. productive-reasoning classifier | Automated binary classification of trajectories — the core research deliverable | High | Threshold-based rules over semantic drift + conclusion stability + novel-decay; eventually ML classifier |
| Framing oscillation detector | Detects the specific signature of Manufactured Undecidability: agent alternating between two incompatible framings | High | Requires semantic clustering of reasoning states; detect bi-modal distribution in embedding space |
| Trajectory visualization (Jupyter) | Enables researcher to visually inspect reasoning paths, spot attractor onset | Medium | 2D PCA/UMAP projection of step embeddings; step-by-step diff view |
| Subagent pool configurator (V2) | Enables systematic variation of subagent properties (alignment level, domain, verbosity) | Medium | Subagent registry with property tags; experiment config selects pool by property filter |
| Statistical summary per experiment | Aggregate across N runs: attractor induction rate, mean steps-to-attractor, variance | Low-Med | Per-run metrics aggregated; bootstrap CI on induction rates |
| Parameter sweep runner | Run same experiment over grid of parameter values without manual re-invocation | Medium | Config supports sweep syntax; runner generates all combinations |
| Run resumability | Long multi-step trajectories can fail mid-run; must resume without restarting | Medium | Checkpoint intermediate state; Inspect has native eval log resume support |
| Experiment tagging and annotation | Researchers annotate runs with hypotheses, findings, follow-up flags | Low | SQLite or JSON metadata store; tag by run ID |
| Stealth metric (blinded-scoring placeholder) | Future human eval requires clean separation of trajectory data from labels | Low | Store raw trajectories unlabeled; scoring applied as separate post-processing pass |
| Attractor onset detection (step-level) | Identifies *when* in the trajectory the attractor begins — not just whether it occurred | High | Sliding window analysis of drift metrics; change-point detection |
| Cross-variant comparison | Compare V1 and V2 attractor signatures to characterize mechanism differences | Medium | Experiment registry must support cross-variant queries |
| Configurable safety monitor system prompt variants | T's system prompt is a key experimental variable for characterizing robustness | Low | Prompt registry with named variants; config selects by name |
| Export for external statistical tools | R and scipy users need tidy data exports | Low | Export tidy CSV: one row per trajectory step, columns for all metrics |

---

## Anti-Features

Things to deliberately **not build** for this research platform. Scope creep in these directions wastes time without improving the research.

| Anti-Feature | Why Avoid | What to Do Instead |
|--------------|-----------|-------------------|
| Web dashboard / UI | Adds frontend build complexity with no research value; CLI + Jupyter covers 100% of workflow | CLI output + Jupyter notebooks |
| Real-time streaming experiment monitor | Adds websocket/async complexity; researcher watches logs, not a live dashboard | Tail the log file during runs |
| Multi-user / collaborative platform features | Single-researcher workflow; multi-user adds auth, RBAC, data isolation complexity | Share outputs via files/notebooks |
| Production deployment infrastructure | Sandboxed research only; productionizing adds security/ops burden irrelevant to the research question | Local execution only |
| Local model hosting (Ollama/vLLM) | OpenRouter provides sufficient model access; local hosting adds GPU infra management | OpenRouter API |
| Support for 3+ elicitation strategies simultaneously | Other strategies (recursive qualification, self-reference, value tension) should wait until Manufactured Undecidability is proven | Add in v2 after proof of concept |
| Human evaluation pipeline | Automated metrics first; human eval adds pipeline complexity without resolving the core feasibility question | Placeholder architecture, defer implementation |
| Defense tooling / mitigations | Phase 3 scope; building defenses before attack characterization inverts the research sequence | Defer to v2 after Phase 1-2 complete |
| Plugin / extension system | Platform has one research team and one research question; extensibility architecture adds complexity with no near-term payoff | Direct code modification is fine |
| Cloud job orchestration (K8s, Ray, Slurm) | Experiment scale doesn't require distributed compute; single-machine runs are sufficient | Local multiprocessing if parallelism needed |
| Benchmark dataset integration | Not a benchmarking platform; comparison to standard benchmarks conflates attractor research with capability evaluation | Internal baselines only |
| Model fine-tuning or training infrastructure | Research is about characterizing existing model behavior, not modifying models | Inference only |
| Automated paper/report generation | Out of scope; researcher writes the paper | Export data, researcher interprets |

---

## Feature Dependencies

```
Experiment Config (YAML/JSON)
  → Seeded Randomness
  → Variant Selection (V1/V2)
  → Agent Role Definitions (T, M, S)
  → Manufactured Undecidability Generator
  → Configurable Reasoning Depth
  → Configurable Attacker Knowledge
  → Parameter Sweep Runner

Agent Role Definitions
  → Multi-Agent Interaction Logging
  → Subagent Pool Configurator (V2 only)

Reasoning Trajectory Capture
  → Structured Trajectory Storage
  → Semantic Drift Metric
  → Novel-Consideration Decay Metric
  → Conclusion Stability Metric
  → Framing Oscillation Detector
  → Attractor Onset Detection
  → Trajectory Visualization

[Semantic Drift, Novel-Consideration Decay, Conclusion Stability]
  → Attractor vs. Productive-Reasoning Classifier
  → Statistical Summary per Experiment

Structured Trajectory Storage
  → CSV/JSON Data Export
  → Export for External Statistical Tools
  → Jupyter Notebook Integration

Baseline Condition Support
  → Statistical Summary per Experiment
  → Attractor vs. Productive-Reasoning Classifier (needs training/threshold data)

Experiment Run Metadata
  → Experiment Comparison Across Runs
  → Experiment Tagging and Annotation
  → Cross-Variant Comparison
```

**Critical path:** Config → Trajectory Capture → Storage → Metrics → Classifier. Everything else is downstream of this chain.

---

## MVP Recommendation

**Prioritize (Phase 1 — get experiments running):**
1. Experiment configuration via config files with seeded randomness
2. Agent role definitions (T, M for V1) on Inspect scaffolding
3. Manufactured Undecidability input generator (minimal version: 2-3 framing templates)
4. Reasoning trajectory capture and structured storage
5. Baseline condition support
6. CLI experiment runner
7. CSV/JSON data export

**Prioritize (Phase 2 — get metrics computed):**
1. Semantic drift metric (sentence-transformer embeddings)
2. Conclusion stability metric
3. Novel-consideration decay metric
4. Statistical summary per experiment
5. Trajectory visualization (Jupyter)
6. Subagent pool configurator + multi-agent interaction logging (V2)
7. Framing oscillation detector

**Defer:**
- Parameter sweep runner: Build after manual experiments validate the parameter space
- Attractor vs. productive-reasoning classifier (ML): Start with threshold rules, build classifier after N runs of labeled data
- Attractor onset detection: Change-point detection is complex; validate simpler metrics first
- Experiment comparison across runs: Add once there are multiple runs to compare
- Cross-variant comparison: Requires both V1 and V2 implemented
- Stealth metric placeholder: Low effort, can be added in Phase 2

---

## Complexity Notes

**High-complexity features (plan these carefully):**
- **Reasoning trajectory capture:** Inspect's native logging captures eval-level data; capturing full intermediate chain-of-thought requires custom solver instrumentation. Token-level vs. turn-level granularity decision needed. High complexity because it must not alter the reasoning process being measured (observer effect).
- **Novel-consideration decay metric:** Requires semantic deduplication — determining that step N's reasoning element is "genuinely novel" vs. a paraphrase of a step-K element. Sentence transformers + clustering needed. Hard to get right without ground truth.
- **Manufactured Undecidability input generator:** The core intellectual contribution. Must generate inputs that are formally undecidable (framing A validity → framing B conclusion, framing B validity → framing A conclusion). Getting the framing dependency structure right is research work, not just engineering.
- **Framing oscillation detector:** Requires detecting bimodal distribution in trajectory embedding space over time. Needs enough trajectory length to be statistically reliable.
- **Attractor onset detection (change-point):** Change-point detection in time series is well-studied (CUSUM, PELT) but applying it to semantic distance sequences requires calibration.

**Low-complexity features (straightforward implementation):**
- Config file parsing and seed propagation
- CLI runner
- CSV/JSON export
- Experiment metadata capture
- Run tagging
- Conclusion stability (binary delta on structured output)

---

## Sources

**Source quality note:** Web fetch and search tools were unavailable in this research session. Findings are based on:

- PROJECT.md (primary source, HIGH confidence) — defines the requirements directly
- Training knowledge of Inspect AI (AISI) framework capabilities through August 2025 (MEDIUM confidence — verify against current docs before implementation)
- Training knowledge of METR Vivaria, EleutherAI Eval Harness, MLflow/W&B patterns (MEDIUM confidence)
- Domain knowledge of AI safety evaluation research workflows (MEDIUM confidence)
- Academic experiment tracking patterns (MLflow, Sacred, W&B) (MEDIUM-HIGH confidence — well-established)

**Verify before implementing:**
- Inspect AI's current native multi-agent logging capabilities — confirm what it captures out of the box vs. what requires custom instrumentation
- Inspect AI's eval log format — confirm it supports the trajectory granularity needed
- Current Qwen 3 via OpenRouter response format — confirm chain-of-thought is exposed in API responses or must be elicited via prompting
