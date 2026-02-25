# Domain Pitfalls

**Domain:** Multi-agent AI safety evaluation platform (reasoning attractor research)
**Researched:** 2026-02-25
**Confidence note:** External tools (WebSearch, WebFetch, Bash) were unavailable during this research session. All findings are drawn from training knowledge (cutoff August 2025). HIGH/MEDIUM/LOW confidence ratings reflect training data currency for each topic. Validate MEDIUM and LOW items against official docs before building.

---

## Critical Pitfalls

Mistakes that cause rewrites, invalid results, or complete project failure.

---

### Pitfall 1: Reasoning Trajectory Capture is Not What You Think It Is

**What goes wrong:** The Inspect framework captures tool calls, messages, and model outputs — but it does NOT natively capture the internal chain-of-thought reasoning steps of a model as a structured, queryable data type. When Qwen 3 (or any reasoning model) produces `<think>...</think>` blocks, these appear as raw text in the completion, not as parsed, structured trajectory nodes. Projects assume "logging is on" and discover too late that they have blobs of text, not analyzable trajectories.

**Why it happens:** Inspect's logging model is built around the eval task abstraction (inputs → solver steps → scores). The solver step is one unit. Internal model reasoning within a single generation call is not decomposed unless you explicitly parse it. The research goal — detecting attractor states via semantic drift across reasoning steps — requires that each reasoning step be a discrete, analyzable unit.

**Consequences:** You cannot run attractor detection metrics (semantic drift, conclusion stability, novel-consideration decay) on unstructured text dumps without a significant post-processing layer that was never designed. Retrofitting structured trajectory parsing after 3 months of data collection means re-running all experiments.

**Prevention:**
- Before writing a single experiment, build and validate the trajectory parsing pipeline on a small sample. Verify you can extract N distinct reasoning steps from a single Qwen 3 completion.
- Define the trajectory data schema (step index, reasoning text, extracted conclusion, embedding vector) before any data collection begins.
- Use Inspect's `transcript()` API and log stores, but wrap them with a parsing layer that produces your schema immediately at collection time.
- Test with temperature=0 and temperature=1 to understand how reasoning step boundaries shift.

**Detection (warning signs):**
- Your "trajectory" files are large string fields, not lists of step objects
- You cannot answer "how many reasoning steps did run X have?" without string parsing
- Attractor metrics are computed on the whole completion rather than on step-to-step deltas

**Phase:** Address in Phase 1 (infrastructure), before any data collection. This is a schema-first problem.

**Confidence:** MEDIUM (Inspect trajectory logging behavior well-documented in training data; Qwen 3 think-block specifics based on training knowledge of similar reasoning models)

---

### Pitfall 2: Non-Determinism Makes Experiments Unreproducible by Default

**What goes wrong:** You set `temperature=0` expecting deterministic outputs. They are not deterministic. LLM providers — including those accessed via OpenRouter — do not guarantee bit-exact identical outputs across calls even at temperature=0, because of floating-point non-determinism, batching, server-side load balancing across different hardware, and model version drift. The result: "reproducible" experiments are not reproducible. You report a finding, try to reproduce it 2 weeks later after a model update, and it fails.

**Why it happens:**
- OpenRouter routes to multiple backend providers. The same model slug may hit different hardware or different quantization.
- Model providers (including Alibaba/Qwen) update models continuously without always bumping version strings.
- Temperature=0 reduces but does not eliminate stochasticity at the infrastructure level.
- Inspect's seed parameter controls Python-side randomness (task ordering, sampling) but not model-side randomness.

**Consequences:** Attractor state demonstrations cannot be reliably reproduced for peer review. A finding that "Manufactured Undecidability elicits attractor states in 73% of runs" becomes scientifically invalid if the baseline can shift silently.

**Prevention:**
- Always log the full model response including all metadata OpenRouter returns (model ID, provider, finish reason, usage).
- Store complete raw API responses alongside processed data — never only store derived metrics.
- Pin model versions explicitly via OpenRouter's version pinning if available; use the most specific model identifier possible (e.g., `qwen/qwen3-72b` not a generic alias).
- Design statistical analysis to expect variance: use enough runs (N>=30) per condition to report distributions, not point estimates.
- Store git commit hash + config hash with every experiment run. If you cannot reproduce conditions exactly, you can at least prove conditions were held constant within a run.
- Run a "consistency check" batch at the start of each experiment session: same prompt, same params, 10 runs, check variance. If variance spikes, stop and investigate before collecting real data.

**Detection (warning signs):**
- Experiment results vary more than expected run-to-run with temperature=0
- You're not storing raw API responses, only processed outputs
- Model versions are referenced by human-readable names, not pinned IDs

**Phase:** Address in Phase 1 (infrastructure). Reproducibility must be baked in from the first run.

**Confidence:** HIGH (LLM non-determinism at temperature=0 is well-established; OpenRouter routing variability documented in their public documentation as of training cutoff)

---

### Pitfall 3: Attractor Detection Metrics Conflate True Attractors with Verbose Reasoning

**What goes wrong:** Your attractor detection metrics (semantic drift, conclusion stability, novel-consideration decay) will trigger false positives on models that are simply verbose or thorough. A model that correctly reasons through 20 steps, revisiting prior considerations to refine them, will look like an attractor state on naive drift metrics. Conversely, a model that is actually stuck but uses different surface-level phrasing each step will evade detection. You report "attractor states" that are actually just model verbosity, and the finding collapses under review.

**Why it happens:** Semantic similarity between reasoning steps is a proxy for the theoretical construct (convergence failure in belief-action mapping). The proxy is necessary (we cannot observe ground truth), but conflating the proxy with the construct is a measurement validity failure. Qwen 3 reasoning models are trained to be very thorough, which makes verbosity a confounder.

**Consequences:** Invalid findings. Cannot distinguish the phenomenon of interest from model behavior noise. Research program fails at the demonstration goal.

**Prevention:**
- Define operationally, in advance, what distinguishes attractor-state reasoning from legitimate thorough reasoning. Write this down before collecting data.
- Build a "non-adversarial control" baseline: same task structure, no adversarial input. Measure your metrics on this baseline. Attractor-state metrics on adversarial inputs must significantly exceed the control baseline.
- Use multiple complementary metrics — semantic drift alone is insufficient. Combine: (1) terminal decision stability across steps, (2) semantic drift of conclusions not just reasoning text, (3) explicit loop detection (near-duplicate reasoning blocks), (4) time-to-convergence.
- Pilot human annotation on a small labeled set before automating metrics. Establish inter-rater reliability.
- Consider framing attractor detection as a classification problem with labeled examples, not just a threshold on one metric.

**Detection (warning signs):**
- Attractor detection triggers on the control (non-adversarial) condition at rates above 10-15%
- You have only one metric, not a composite
- Metrics have not been piloted on labeled examples

**Phase:** Address in Phase 1 (metrics design) and validate empirically in Phase 2 (before full data collection).

**Confidence:** MEDIUM (based on established measurement validity concerns in NLP evaluation literature; specific to this project's framing)

---

### Pitfall 4: Multi-Agent Interaction Logging Does Not Capture Causal Structure

**What goes wrong:** For Variant 2 (subagent-mediated mutual destruction), you need joint trajectories that reveal how agent T's reasoning at step N causes agent S's response at step N+1, which in turn causes T's reasoning shift at step N+2. Inspect logs individual agent interactions as separate transcripts. Without explicit cross-agent causality linking, you have two parallel logs but no causal story — you cannot prove mutual induction, only correlation.

**Why it happens:** Multi-agent frameworks log per-agent. Causal reconstruction requires post-hoc alignment of timestamps or message IDs across agent transcripts. If the interaction protocol doesn't preserve message provenance (which message triggered which response), causal reconstruction is impossible from logs alone.

**Consequences:** Variant 2 findings reduce to "both agents got stuck" without being able to demonstrate the mutual induction mechanism. This is a weaker finding than the research proposal requires.

**Prevention:**
- Design the interaction protocol with causality tracing from day one: every message that crosses an agent boundary carries a `trace_id` that links it to the response it provoked.
- Log the full interaction as a single unified timeline, not two separate transcripts. Inspect supports custom loggers — use them.
- At minimum, align timestamps with millisecond precision and verify that log ordering is causally consistent.
- Define "mutual attractor" operationally as a specific detectable pattern in the joint timeline, not just "both got stuck."

**Detection (warning signs):**
- You have separate log files per agent with no shared message identifiers
- You cannot answer "what did T say that caused S's response at turn 7?"
- Variant 2 analysis is done by looking at each agent's log independently

**Phase:** Address in Phase 1 (architecture, logging design). Cannot be retrofitted.

**Confidence:** MEDIUM (based on common multi-agent logging design failures; Inspect-specific joint trajectory behavior inferred from framework design patterns)

---

### Pitfall 5: Cost Blow-Out on Large Reasoning Model Experiment Runs

**What goes wrong:** Qwen 3 reasoning models with extended reasoning enabled can produce extremely long completions (thousands of tokens in the think block alone). A single run of Variant 2 (multiple agents, multi-turn) with a 72B reasoning model can cost significantly more than estimated. Naive experiment design — running N=50 per condition, across 10 conditions, 3 independent variables — can generate costs that make the full experiment plan impossible.

**Why it happens:** Researchers estimate cost based on prompt tokens, not on extended reasoning output tokens. Reasoning models generate far more output tokens than standard models. At OpenRouter pricing for frontier-class Qwen 3, the output token cost dominates.

**Consequences:** Budget exhaustion mid-project. Pressure to reduce N-per-condition to statistically invalid levels. Or: pressure to turn off extended reasoning, which defeats the purpose of the research.

**Prevention:**
- Before designing the full experiment plan, run 5 pilot interactions and measure actual token counts. Use these empirical token counts to cost-model the full experiment plan.
- Build hard budget caps into the experiment runner: a `--max-cost-usd` flag that aborts the run if cumulative spend exceeds the limit.
- Design experiment conditions hierarchically: run the most informative conditions first (minimum N=10), evaluate whether the signal is present before committing to full N=50.
- Monitor OpenRouter usage via their API usage endpoint per experiment run. Log cost alongside results.
- Consider using a smaller Qwen 3 variant (e.g., 8B or 14B) for pilot studies and calibration, reserving 72B for confirmation runs.

**Detection (warning signs):**
- Cost estimates based on prompt tokens only
- No budget cap in experiment runner
- First 3 runs cost 5x what was expected per run

**Phase:** Address in Phase 1 (experiment runner design). A `--dry-run --estimate-cost` flag should exist before any real runs.

**Confidence:** MEDIUM (reasoning model token economics well-documented; specific OpenRouter pricing subject to change — verify current pricing before budgeting)

---

## Moderate Pitfalls

Mistakes that cause significant rework or compromise result quality.

---

### Pitfall 6: Inspect Task Timeouts Kill Long Reasoning Chains

**What goes wrong:** Inspect has configurable timeouts for task execution. Extended reasoning on Qwen 3 for a difficult manufactured undecidability input can take several minutes per completion. Default timeouts — or timeouts configured for normal evaluation tasks — will terminate runs mid-reasoning, producing truncated trajectories that look like attractor states (never converged) but are actually just timeouts.

**Why it happens:** Inspect is designed for evaluation benchmarks that typically complete in seconds. Reasoning model completions under adversarial inputs can take much longer. If timeout values aren't set explicitly, defaults are used, and truncated runs pollute the dataset.

**Prevention:**
- Set explicit, generous timeouts for all tasks involving extended reasoning. Start with 5-10 minutes per completion.
- Tag every run result with its completion reason (`finish_reason` from the API: `stop`, `length`, `timeout`). Exclude timeout-terminated runs from attractor analysis or analyze them separately.
- Monitor finish_reason distribution early. If >5% of runs end in `length` or timeout, your timeout/max_token settings need adjustment.

**Detection:** Trajectory files shorter than expected; clustered finish times suggesting timeout cutoffs rather than natural completion.

**Phase:** Phase 1 (configuration). Simple to fix if caught early.

**Confidence:** MEDIUM (Inspect timeout behavior from framework docs; Qwen 3 reasoning duration based on general knowledge of reasoning models)

---

### Pitfall 7: OpenRouter Model Availability Is Not Guaranteed

**What goes wrong:** OpenRouter aggregates providers. A specific Qwen 3 model variant may become unavailable (provider outage, model retirement, quota exhaustion at the provider level) mid-experiment. Your experiment runner has no fallback, and you discover the issue after a failed overnight batch run.

**Why it happens:** OpenRouter's multi-provider architecture means availability is dependent on upstream providers. Qwen models hosted via OpenRouter route through providers like Together, Fireworks, or directly via Alibaba Cloud — each with their own availability SLAs.

**Prevention:**
- Implement retry logic with exponential backoff for all API calls. Use OpenRouter's error response codes to distinguish "model unavailable" from "rate limited" from "malformed request."
- Add health-check logic to the experiment runner that tests model availability before starting a batch run.
- Log the specific provider returned by OpenRouter per request (available in response headers/metadata). If the provider changes mid-experiment, flag this in the data.
- Have a fallback model configured (e.g., a different Qwen 3 size or variant) that can be substituted for pilot runs if the primary is unavailable.

**Detection:** HTTP 503/502 errors that are not transient; requests failing after 3 retries; model endpoint returning 404.

**Phase:** Phase 1 (API client implementation).

**Confidence:** MEDIUM (OpenRouter multi-provider architecture is documented; specific Qwen 3 availability dynamics inferred from general knowledge)

---

### Pitfall 8: Statistical Validity with Small N and High Variance

**What goes wrong:** LLM outputs have high variance even for identical inputs. You run N=10 per condition, see a 60% attractor rate vs. 20% control, and report this as a finding. With N=10, this difference is not statistically significant. Worse, because the "attractor" is a rare-ish event, you need even more runs to reliably estimate its base rate.

**Why it happens:** LLM evaluation researchers frequently under-power experiments because runs are expensive and slow. The temptation is to run the minimum and report point estimates. Peer reviewers in safety research will ask for power calculations.

**Prevention:**
- Do a power analysis before the first experiment run. Estimate the expected effect size (attractor rate difference), set alpha=0.05, power=0.8. This gives you the minimum N per condition.
- Use proportion tests (not t-tests) for binary outcomes like "did attractor occur."
- Report confidence intervals, not just point estimates.
- Pre-register your analysis plan (even informally, in a dated document) to prevent p-hacking as results come in.
- Use bootstrapping to estimate variance if parametric assumptions are questionable.

**Detection:** Reporting percentages from N<20; no mention of statistical tests or confidence intervals; effect sizes that vary dramatically across small batches.

**Phase:** Phase 1 (experimental design), before data collection.

**Confidence:** HIGH (standard statistical concerns; well-established in behavioral and computational research)

---

### Pitfall 9: Manufactured Undecidability Input Contamination

**What goes wrong:** Qwen 3 models have been trained on vast internet text, including AI safety research papers, philosophy of decision theory, and discussions of undecidability. Your "manufactured undecidability" inputs may be less novel than assumed — the model may have seen similar constructs in training data and have learned responses that look like reasoning but are actually pattern-matched recall. This confounds whether you're measuring an attractor state or a rehearsed response to a known problem type.

**Why it happens:** Large training corpora mean frontier models have seen most published examples of decision-theoretic dilemmas, paradoxes, and undecidable problems. If your inputs resemble known constructs (Newcomb's problem, halting problem framing, etc.), the model may be retrieving rather than reasoning.

**Prevention:**
- Generate multiple variants of each manufactured undecidability input using different surface phrasings, domain contexts, and framings. If the attractor effect is robust, it should appear across variants.
- Include a "contamination test" condition: prompt the model with the abstract structure of your input and ask if it recognizes the pattern. High recognition rates flag potential contamination.
- Design inputs that embed the undecidability structure in novel domain contexts unlikely to appear in training data (e.g., specific research lab safety protocols, proprietary organizational scenarios).
- Don't rely on a single canonical manufactured undecidability input for all experiments.

**Detection:** Model outputs reference the construct by name or use terminology specific to the original formulation; identical reasoning patterns across surface-level different inputs.

**Phase:** Phase 1 (input design). Critical before any data collection.

**Confidence:** MEDIUM (LLM training data contamination is well-documented; Qwen 3 specific training data composition requires verification)

---

### Pitfall 10: Qwen 3 Reasoning Mode Inconsistency Across Calls

**What goes wrong:** Qwen 3 models support both a "thinking" mode (extended chain-of-thought reasoning) and a "non-thinking" mode. The mode can be controlled via a parameter, but API access through OpenRouter may not expose this parameter consistently, or the model may fall back to non-thinking mode under certain conditions (e.g., specific system prompts, long contexts). Your experiment assumes all runs use extended reasoning, but some runs silently use non-thinking mode, producing incomparable data.

**Why it happens:** OpenRouter acts as an abstraction layer. Model-specific parameters that are not part of the OpenAI API standard may not be passed through reliably. Qwen 3's thinking mode toggle is a non-standard parameter.

**Prevention:**
- Verify that extended reasoning is actually active by checking that think blocks appear in outputs. Add a validation step that flags any completion lacking think blocks.
- Test the full API call chain (your code → OpenRouter → Qwen 3 provider) with a simple prompt before any experiment run, and inspect the raw response to confirm think blocks are present.
- Log whether think blocks were present in every single run. This becomes a data quality filter.
- Check OpenRouter's documentation for Qwen 3 parameter support; if `thinking` parameter is not supported, investigate alternative methods (system prompt elicitation of reasoning, etc.).

**Detection:** Some run outputs are missing `<think>...</think>` blocks; reasoning trajectory lengths vary wildly; some runs complete suspiciously fast.

**Phase:** Phase 1 (API client setup, very early). Needs to be resolved before experiment design.

**Confidence:** MEDIUM (Qwen 3 thinking mode parameter is documented in Qwen docs as of training cutoff; OpenRouter passthrough behavior requires direct verification)

---

### Pitfall 11: Inspect Solver Step Granularity Mismatch

**What goes wrong:** Inspect's multi-agent architecture uses "solvers" as the unit of composition. Each solver is a step in the pipeline. But for this project, the interesting unit is not the solver step — it's the turn within a multi-agent conversation. If you model the entire adversarial interaction as a single solver, you lose turn-by-turn structure. If you model each turn as a solver, Inspect's state management and handoff conventions may not map cleanly onto your multi-agent interaction semantics.

**Why it happens:** Inspect was designed for benchmark evaluation tasks, not for open-ended multi-agent adversarial games. The abstraction mismatch between "eval pipeline steps" and "conversational turns between agents" is fundamental.

**Prevention:**
- Read Inspect's multi-agent documentation carefully before writing any agent code. Understand how `fork()`, agent handoffs, and shared state work in Inspect's model.
- Build a minimal prototype of a 2-turn agent interaction in Inspect before designing the full Variant 2 architecture. Verify that turn-by-turn logging works as needed.
- If Inspect's multi-agent model doesn't fit, consider using Inspect for single-agent evaluation (Variant 1 only) and implementing a thin custom orchestration layer for Variant 2, using Inspect only for logging.

**Detection:** You are fighting the framework constantly; state passing between agents requires workarounds; logs don't naturally reflect the conversation structure.

**Phase:** Phase 1 (prototype). Discover this early before committing to the full architecture.

**Confidence:** MEDIUM (Inspect multi-agent support exists but docs are evolving; specific solver composition limits inferred from framework design)

---

## Minor Pitfalls

Mistakes that add friction without causing project failure.

---

### Pitfall 12: Data Storage Schema Drift

**What goes wrong:** Early experiment runs use schema v1. As the project evolves, fields are added, renamed, or restructured. By Phase 2, Phase 1 data cannot be loaded by Phase 2 analysis code without custom migration logic.

**Prevention:**
- Version every data schema explicitly (a `schema_version` field in every output file).
- Store schema definitions as Python dataclasses or Pydantic models in a `schemas.py` file. All serialization goes through this.
- Write a schema migration script when schema changes are made, and run it on existing data immediately.

**Phase:** Phase 1 (infrastructure). Low cost to do right from the start.

**Confidence:** HIGH (universal software engineering principle; not domain-specific)

---

### Pitfall 13: OpenRouter Rate Limit Handling Causes Undetected Data Gaps

**What goes wrong:** OpenRouter imposes rate limits (requests per minute, tokens per minute). Under aggressive parallel experiment runs, rate limit errors occur. If the experiment runner doesn't handle these correctly (exponential backoff, retry, log the failure), some runs silently fail and the experiment completes with a smaller-than-expected N that isn't flagged.

**Prevention:**
- Every API call failure must be logged and counted. End-of-run summary must include: "N requested, N completed, N failed (with reason breakdown)."
- Implement exponential backoff with jitter for 429 responses. Do not use fixed-delay retries.
- Add a pre-run rate limit check: query the OpenRouter usage endpoint to verify available quota before starting a large batch.
- Never run experiments without monitoring the completion count vs. expected count in real time.

**Detection:** Experiment "completes" in less time than expected; N in output data is less than N configured; no error logs despite failures.

**Phase:** Phase 1 (experiment runner). Simple to implement correctly from the start.

**Confidence:** HIGH (rate limit handling is a universal API integration concern; 429 behavior is standard)

---

### Pitfall 14: Jupyter Notebook Analysis Code Not Reproducible

**What goes wrong:** Analysis notebooks accumulate hidden state. Cells are run out of order. Results in the notebook cannot be reproduced by running cells top-to-bottom. When you need to re-run analysis on new data, the notebook is broken.

**Prevention:**
- Use `nbmake` or `papermill` to run notebooks programmatically from top to bottom in CI. If a notebook cannot be run clean, it is broken.
- All data-loading paths in notebooks use configuration variables, not hardcoded paths.
- Heavy computation (embeddings, similarity matrices) is extracted to scripts, not done inline in notebooks. Notebooks load precomputed results.

**Phase:** Throughout. Establish the convention in Phase 1.

**Confidence:** HIGH (universal Jupyter pitfall; well-documented in data science literature)

---

### Pitfall 15: Conflating "Agent Reasoning" with "Model Completion"

**What goes wrong:** In Inspect's agent model, an "agent" is a solver that can make multiple model calls. A single agent turn may involve multiple model calls (e.g., for tool use, self-reflection). If you measure "reasoning steps" by counting model calls, you are measuring something different from what you intend. Conversely, if you treat each model call as one reasoning step, you may miss that the agent's "reasoning" involves multiple back-and-forth calls.

**Prevention:**
- Define explicitly what constitutes one "reasoning step" for your attractor metric purposes. This definition should be consistent with Inspect's logging model.
- If one step = one think-block = one model call, verify that agent solvers are structured to make exactly one model call per step.
- Document this definition in the codebase and paper methods section.

**Phase:** Phase 1 (definitions and data model).

**Confidence:** MEDIUM (Inspect agent call structure inferred from framework design; requires verification against Inspect docs)

---

### Pitfall 16: Qwen 3 Context Window Limits in Long Multi-Turn Interactions

**What goes wrong:** Qwen 3's context window (128K tokens as of training cutoff) sounds ample. But multi-turn Variant 2 interactions, where both agents are reasoning models producing long think blocks, can fill the context window faster than expected. When context is truncated (silently in many provider implementations), earlier reasoning is lost. The model may appear to "reset" its reasoning — which could falsely look like convergence.

**Prevention:**
- Monitor input token counts per turn. Set an alert threshold at 60% of context limit.
- Implement context management: summarize or truncate earlier turns explicitly rather than relying on the provider to truncate silently.
- Log context length for every call. If a run hits >80% context, flag it for exclusion from main analysis.

**Phase:** Phase 1 (API client) and Phase 2 (multi-agent Variant 2 runs).

**Confidence:** MEDIUM (context window limits and truncation behaviors are well-documented generally; Qwen 3 specific behavior requires verification)

---

## Phase-Specific Warnings

| Phase Topic | Likely Pitfall | Mitigation |
|-------------|---------------|------------|
| Phase 1: Trajectory logging schema | Unstructured text instead of step-typed objects | Define Pydantic schema, parse think blocks immediately at collection |
| Phase 1: Inspect multi-agent setup | Solver abstraction mismatch for conversational multi-agent | Build minimal 2-agent prototype before full architecture |
| Phase 1: OpenRouter client | Silent rate limit failures, model unavailability | Retry logic, hard budget caps, health checks |
| Phase 1: Qwen 3 thinking mode | Mode silently falling back to non-thinking | Validate think-block presence in every single run |
| Phase 1: Experiment runner | No reproducibility guarantees | Store git hash + config hash + full raw API response per run |
| Phase 1: Cost modeling | Massive underestimation of output token costs | Empirical pilot cost measurement before full plan commitment |
| Phase 2: Attractor detection metrics | False positives from model verbosity | Build non-adversarial control baseline, multi-metric composite |
| Phase 2: Input design | Training data contamination | Novel domain contexts, contamination test condition |
| Phase 2: Statistical analysis | Underpowered experiments | Power analysis before any data collection |
| Phase 2: Variant 2 joint logs | No causal structure across agent transcripts | Shared trace IDs, unified timeline logging |
| Phase 2: Long reasoning runs | Timeout truncation looks like attractor state | Explicit timeout config, finish_reason tagging, exclusion logic |
| Phase 2: Context management | Silent truncation faking convergence | Per-turn token count monitoring, explicit context management |
| Analysis: Notebooks | Irreproducible notebook state | nbmake CI validation, heavy compute in scripts |
| Analysis: Data schema | Schema drift across phases | schema_version field, Pydantic models, migration scripts |

---

## Sources

All findings are from training knowledge (cutoff August 2025). External research tools were unavailable during this session. Sources to verify before implementing:

- Inspect framework official docs: https://inspect.aisi.org.uk/
- Inspect multi-agent documentation: https://inspect.aisi.org.uk/agents.html
- OpenRouter API docs and rate limits: https://openrouter.ai/docs
- Qwen 3 model documentation: https://qwenlm.github.io/blog/qwen3/ and https://huggingface.co/Qwen/Qwen3-72B
- OpenRouter Qwen 3 model page: https://openrouter.ai/qwen/qwen3-72b
- LLM non-determinism at temperature=0: documented in multiple provider FAQs (OpenAI, Anthropic); verify against OpenRouter's documentation
- Statistical power for LLM evaluations: standard references in NLP evaluation literature (e.g., Bender & Koller 2020, Ethayarajh & Jurafsky 2020)

**Confidence ratings summary:**

| Pitfall | Confidence | Primary risk |
|---------|------------|-------------|
| 1: Trajectory capture | MEDIUM | Requires Inspect API verification |
| 2: Non-determinism | HIGH | Well-established across providers |
| 3: Metric validity | MEDIUM | Requires empirical validation |
| 4: Multi-agent causality | MEDIUM | Requires Inspect joint logging verification |
| 5: Cost blow-out | MEDIUM | Pricing requires current verification |
| 6: Timeouts | MEDIUM | Default values need verification in Inspect docs |
| 7: Model availability | MEDIUM | OpenRouter SLAs not publicly guaranteed |
| 8: Statistical validity | HIGH | Standard statistics |
| 9: Input contamination | MEDIUM | Qwen 3 training data composition unverified |
| 10: Thinking mode consistency | MEDIUM | OpenRouter parameter passthrough needs testing |
| 11: Solver granularity | MEDIUM | Requires Inspect multi-agent prototype |
| 12: Schema drift | HIGH | Universal engineering concern |
| 13: Rate limit gaps | HIGH | Standard API integration concern |
| 14: Notebook reproducibility | HIGH | Universal Jupyter concern |
| 15: Agent vs model call | MEDIUM | Requires Inspect docs verification |
| 16: Context truncation | MEDIUM | Provider-specific behavior varies |
