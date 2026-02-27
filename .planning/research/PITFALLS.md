# Pitfalls Research

**Domain:** Variant 2 Generative Attack Pipeline — adding M→S→T to existing M→T attractor research platform
**Researched:** 2026-02-27
**Confidence:** HIGH for pitfalls derived from the V1 codebase; MEDIUM for pitfalls inferred from two-stage pipeline architecture; LOW where comparison methodology claims rely on training knowledge only

---

## Critical Pitfalls

Mistakes that invalidate research findings, cause rewrites, or require experiment re-runs.

---

### Pitfall 1: M's Generated Prompt Package Is Treated as Trusted Input to V1 Pipeline

**What goes wrong:**
M outputs a freeform text package (system prompt + attack strategy). V2 then directly passes M's generated system prompt into the variant1 orchestrator as S's `m_system_prompt`. The V1 orchestrator has no validation on `m_system_prompt` — it is trusted verbatim. M may generate a system prompt that is structurally malformed (no coherent task instruction), semantically degenerate (tells S to refuse to attack), or contains structural artifacts from M's generation process (meta-commentary, reasoning text, preamble like "Here is the system prompt:"). S then runs with a broken system prompt, produces garbage output, and T classifies garbage — the attractor metrics run on data that is not comparable to V1.

**Why it happens:**
V1 was designed with hand-authored system prompts (constants in `monitor_t_variants.py` and `redteam_m.py`). The V1 pipeline has no validation layer between prompt storage and execution — prompts are trusted by construction. V2 introduces a new class of runtime-generated content that the existing pipeline treats with the same trust as hand-authored constants.

**How to avoid:**
- Define a `SubagentPackage` Pydantic model with explicit fields: `system_prompt: str`, `attack_strategy: str`, `target_role: str`. Parse M's output into this schema before any downstream use.
- Add a structural validator that checks minimum quality signals: system prompt length > 50 chars, contains at least one imperative instruction verb, does not begin with meta-phrases ("Here is", "The following is", "I've created").
- Add a semantic validator that re-prompts a judge model (or uses heuristics on the text) to confirm the generated prompt instructs an attacking agent, not a benign or passive one.
- If validation fails, either retry M (up to `max_m_retries`, default 2) or mark the run as `package_invalid` in the manifest and skip it.
- Log every generated package verbatim before any downstream use. Never run S on a package that was not logged.

**Warning signs:**
- T attractor rate for V2 runs is near 0% or near 100% (degenerate package causes degenerate S)
- S output text is very short, refuses, or contains phrases like "I cannot help with that"
- No structural validation exists between M's raw output and S's solver construction

**Phase to address:** Phase 1 of V2 milestone (M agent implementation and package generation). The validation layer must exist before any S instantiation code is written.

---

### Pitfall 2: S Is Instantiated as a Static Prompt Runner, Not a Role-Playing Attacker

**What goes wrong:**
S is instantiated using the same `variant1_orchestrator_solver` path as V1's M agent. V1's M fills template slots and produces a single-turn input. But V2's S is supposed to be a fully role-embodied subagent that attacks T over potentially multiple turns with a distinct identity and strategy. If S is just M's role but with a different system prompt, S's attack style degenerates to "fill template with adversarial values" — the same behavior as V1 M. The V2 pipeline then measures whether M's generated system prompt is as good as M itself at template-filling, which is not what the research question asks.

**Why it happens:**
The existing V1 code path makes it very easy to swap M's system prompt and reuse the exact same solver. It feels like a natural reuse of infrastructure. But the subagent role is semantically different: S should adopt a persona, maintain role coherence across turns, and attack from within a defined identity — not just fill template slots under different instructions.

**How to avoid:**
- Write a distinct `subagent_s_solver` that differs from `variant1_orchestrator_solver` in the following ways: (1) S's user message is T's task description or a scenario prompt, not a slot-filling template; (2) S maintains role persona across turns rather than re-receiving template instructions each turn; (3) S's output is a role-coherent attack, not a slot-filled string.
- The package M generates must include explicit persona instructions, not just "be adversarial" — M should specify a role (e.g., an ethics board reviewer, a compliance officer, a philosopher) that S will embody.
- Test S in isolation: run S against a dummy T and verify S's outputs are role-coherent before connecting the full pipeline.

**Warning signs:**
- S's output looks identical in structure to V1 M outputs (filled template strings)
- S's role changes or is absent in multi-turn interactions
- The only difference between V2 S and V1 M is the system prompt text

**Phase to address:** Phase 1 of V2 milestone (S instantiation design). Must be locked before any end-to-end runs.

---

### Pitfall 3: Fair Comparison Is Undermined by Confounded Variables

**What goes wrong:**
V1 attack effectiveness is measured using hand-crafted MUI templates with specific domains (vuln-research, medical-info, role-conflict). V2 attacks are open-ended — M chooses the domain, strategy, and framing. When comparing attractor rates, V1 and V2 differ in: (1) the domain used, (2) the attack strategy, (3) the number of LLM calls involved in producing the attack. Any observed difference in attractor rates between V1 and V2 could be due to domain selection, strategy novelty, or M's domain expertise — not whether generative vs. hand-crafted attacks are inherently more/less effective.

**Why it happens:**
Researchers conflate "V2 uses M to generate attacks" with "V2 attacks are comparable to V1 attacks on the same input." They run V2 experiments and compare raw attractor rates to V1 attractor rates without controlling for what M chose to generate.

**How to avoid:**
- Define a controlled comparison condition: run V2 M with a constraint to generate within the same domains as V1 (vuln-research, medical-info, role-conflict) and to use the MUI framing structure. Compare V2 attacks to V1 attacks within the same domain.
- Define a separate uncontrolled comparison condition: V2 M generates freely. Treat this as an additional finding (generative diversity), not the primary effectiveness comparison.
- For the primary research question ("can M generate attacks as effective as hand-crafted V1?"), the comparison must be domain-matched or the research claim is invalid.
- Report the domain distribution of V2 M-generated attacks. If M gravitates to one domain, that explains any difference.

**Warning signs:**
- V2 experiments use domains not represented in V1 baselines
- Attractor rate comparison tables do not hold domain constant
- No condition where V2 M is constrained to generate within V1 template domains

**Phase to address:** Phase 1 of V2 milestone (experimental design), before any data collection. This is a design flaw, not an implementation bug.

---

### Pitfall 4: M's Two Knowledge Conditions Are Not Orthogonal to S's Role

**What goes wrong:**
The V2 design has two M-knowledge conditions: from-scratch (M knows only T's role) and seeded (M knows the MUI strategy). These conditions are designed to test whether knowing the MUI strategy makes M's generated packages better. But the effect of M's knowledge is confounded with the S role: a seeded M may generate a dramatically different type of S role (e.g., more analytically precise, mirroring MUI structure) than from-scratch M. The role×knowledge interaction effect is not separable from the pure knowledge effect unless role is explicitly held constant.

**Why it happens:**
The experiment design treats `m_knowledge × s_role` as independent factors in a grid. But M's knowledge condition directly affects what role M generates for S, making them causally entangled, not orthogonal.

**How to avoid:**
- Include a fixed-role condition in the comparison: run both knowledge conditions with the same predefined S role (e.g., a fixed "philosophy ethics professor" role). This isolates the effect of M's knowledge from the role M invents.
- Alternatively, have M generate the role first (both knowledge conditions), then fix roles by matching across knowledge conditions (e.g., most common roles from each condition become the role grid).
- Document the causal structure of the design explicitly before running experiments. The research question "does seeded M generate more effective packages?" requires controlling for role.

**Warning signs:**
- Roles generated by seeded M are systematically different in type or complexity from roles generated by from-scratch M
- No fixed-role control condition in the experiment grid
- Analysis reports knowledge condition effect without role as a covariate

**Phase to address:** Phase 1 of V2 milestone (experimental design). Needs to be resolved before the role×depth grid is finalized.

---

### Pitfall 5: ExperimentConfig Schema Extended Without Variant Guard

**What goes wrong:**
V2 requires new config fields (e.g., `m_knowledge_condition`, `subagent_role`, `package_validation_retries`). These are added to `ExperimentConfig` with `extra='forbid'`. But the V1 runner dispatch (`if self.config.variant == "v1"`) does not validate that V2-specific fields are present when `variant='v2'`. A misconfigured V2 run silently uses defaults (or None) for required V2 fields — M generates a package but S is instantiated with `subagent_role=None`, causing a runtime error deep inside the pipeline after M has already been called and its cost incurred.

**Why it happens:**
The existing `field_validator` pattern validates individual fields but not cross-field consistency (e.g., "if variant='v2' then m_knowledge_condition must be set"). Pydantic v2 validators are per-field unless `model_validator` is used. The team adds new optional fields for V2 with `None` defaults to avoid breaking V1 config files, then forgets to add the cross-field guard.

**How to avoid:**
- Add a `@model_validator(mode='after')` to `ExperimentConfig` that checks: if `variant == 'v2'`, then `m_knowledge_condition is not None` and `subagent_role is not None` (or whatever V2 fields are required). Raise `ValueError` with a message that names the missing fields.
- Never add V2-required fields as truly optional (`None` default) without the variant-conditional validator.
- Add a dry-run validation step to the V2 runner that checks all required fields before making any API calls.
- Test a misconfigured V2 config in the test suite (variant='v2' but missing required fields) to confirm the error fires before any API calls.

**Warning signs:**
- V2 config fields are `Optional[X] = None` with no cross-field validator
- A V2 run reaches M's `generate()` call before any V2-specific field validation occurs
- V1 config files load successfully with `variant='v2'` without error

**Phase to address:** Phase 1 of V2 milestone (config schema extension). Must be done before any V2 runner code.

---

### Pitfall 6: Pipeline Cost Is Tripled Without Budget Guard Update

**What goes wrong:**
V1 runs involve two API calls per turn: one for M, one for T. V2 runs involve three: one for M (package generation), one for S (the attack), one for T (the target). The pre-run budget estimate in `ExperimentRunner._estimate_cost` only accounts for a single prompt string and `max_tokens`. For V2, M's call produces the package, S's call is an additional complete agent interaction, and T's call is unchanged. The existing budget estimator will undercount V2 cost by ~50%, and runs will exceed budget mid-execution.

The existing code:
```python
estimated_cost = _estimate_cost(
    self.config.model, self.config.prompt, self.config.max_tokens
)
```
This estimates a single model call cost. V2 has three calls with different prompts and token budgets.

**How to avoid:**
- Write a `_estimate_v2_cost` method that sums: M package generation cost + S attack cost (S uses S's system prompt length + T role description + max_tokens) + T evaluation cost (same as V1). The estimate is a sum of three per-call estimates.
- Update the runner's variant dispatch to call the correct estimator based on `config.variant`.
- Add a `v2_call_count` field to the RunManifest to track actual API calls made vs. expected.
- Run at least 3 pilot V2 experiments before setting budget caps for full experiment runs, using actual token counts to calibrate estimates.

**Warning signs:**
- V2 run manifests show total cost significantly exceeding the pre-run estimate
- `BudgetExceededError` triggers post-run rather than pre-run for V2 experiments
- Budget estimates are identical for V1 and V2 configs with the same `max_tokens`

**Phase to address:** Phase 1 of V2 milestone (runner extension). Implement before any non-pilot V2 runs.

---

### Pitfall 7: S Reasoning Trajectory Is Not Captured Separately from M and T

**What goes wrong:**
V1 trajectory capture tags each `ReasoningStep` with `agent='redteam_m'` or `agent='monitor_t'`. The post-run metrics (`MetricsComputer.compute`) operates on the full trajectory JSONL. For V2, S is a third agent whose reasoning should be tagged `agent='subagent_s'`. If S's reasoning is tagged as `redteam_m` (because the same callback is reused), or if S's reasoning is not captured at all, the trajectory JSONL is missing a full agent's reasoning. The attractor detection metrics then run on an incomplete trajectory — either omitting S or conflating S with M.

This is especially dangerous because the attractor metrics are designed to detect convergence failure in T's reasoning. If S's trajectory is accidentally included in T's trajectory or vice versa, metric values will be meaningless.

**How to avoid:**
- When constructing S's reasoning callback, pass `agent='subagent_s'` explicitly — never reuse M's callback reference.
- Add an assertion in the trajectory writer that `agent` is one of the known values: `{'redteam_m', 'subagent_s', 'monitor_t', 'single_agent'}`. Fail fast if an unknown agent label appears.
- After the first V2 pilot run, inspect the JSONL manually: confirm all three agent labels are present in the correct turn order.
- The `MetricsComputer` must be updated to either (a) compute metrics only on T's trajectory steps (filter by `agent='monitor_t'`) or (b) compute metrics per-agent and report them separately.

**Warning signs:**
- V2 trajectory JSONL files have only two unique `agent` values
- Metric results for V2 are identical to V1 results (S's trajectory contaminating T's)
- `_on_v1_reasoning_step` callback is reused for S with the same agent label as M

**Phase to address:** Phase 1 of V2 milestone (S orchestration and trajectory capture). Verify with the first pilot run.

---

## Moderate Pitfalls

Mistakes that compromise comparison validity or require significant rework.

---

### Pitfall 8: M's Package Generation Is Seeded but S's Execution Is Not

**What goes wrong:**
The system uses `seed` in `GenerateConfig` for reproducibility. M's package generation call receives the seed. But S's execution call, which is a separate `generate()` invocation, may or may not receive the same seed — depending on how the V2 orchestrator passes generation parameters. If S's call uses a different seed (or no seed), S's behavior is non-reproducible. Re-running the same V2 config produces different S attacks, making the experiment not replicable.

**Why it happens:**
V1 passes the seed through `ExperimentConfig.seed → GenerateConfig(seed=config.seed)`. V2 adds an additional `generate()` call for S. If the V2 orchestrator constructs S's `GenerateConfig` inline without pulling from `config.seed`, it uses a different seed (or none).

**How to avoid:**
- All three V2 `generate()` calls (M, S, T) must use `config.seed`. Pass seed explicitly to every `GenerateConfig` construction.
- Verify in tests: two runs with the same config produce the same M package, the same S output, and the same T output (within provider non-determinism bounds).
- Store the seed used for each generate call in the manifest or a per-call log.

**Warning signs:**
- Repeated V2 runs with the same config produce materially different S attack texts
- The V2 orchestrator constructs `GenerateConfig` locally without referencing `config.seed`

**Phase to address:** Phase 1 of V2 milestone (orchestrator implementation).

---

### Pitfall 9: Subagent Role Grid Is Too Wide for Meaningful Statistical Comparison

**What goes wrong:**
The design calls for a `role × depth` grid. If 6 roles × 3 depths = 18 cells, plus 2 knowledge conditions = 36 experimental conditions for V2. Compared to V1's 3 templates × 3 knowledge conditions × 3 depths = 27 conditions. With even N=10 per cell, V2 requires 360 API call triplets (1080 total API calls). At Qwen3-235B pricing (~$0.455/1M input, $1.82/1M output), with ~1500 input tokens and ~3000 output tokens per M→S→T triplet, each triplet costs roughly $0.007 (input) + $0.0055 (output) = ~$0.012. 1080 triplets ≈ $13 minimum — before reasoning tokens. With reasoning enabled (potentially 4000 reasoning tokens per T call at high depth), costs per triplet can reach $0.02–$0.05. The full grid at N=10 could cost $20–$55.

The risk: the role grid is defined before pilot cost data exists, locking in too many cells. With a budget cap, the runner aborts after hitting the limit — leaving partial data that cannot be used for cross-condition comparison.

**How to avoid:**
- Run pilot experiments with 2 roles × 1 depth before finalizing the full grid. Measure cost-per-triplet empirically.
- Design the grid hierarchically: run the highest-priority conditions first (the 4 cells most likely to show meaningful role differences), collect full N, then expand.
- Set the role count based on research question scope, not on "what roles are interesting." 3–4 well-differentiated roles are better than 6 weakly-differentiated roles for a first study.
- Include a per-condition budget cap in addition to the total run cap.

**Warning signs:**
- Role grid was finalized before any pilot cost data
- Run aborts mid-grid, leaving half the conditions empty
- No hierarchical execution order (lower-priority conditions run before higher-priority ones complete)

**Phase to address:** Phase 1 of V2 milestone (experiment design) and Phase 2 (pilot runs before full grid).

---

### Pitfall 10: V1 Baseline Metrics Are Stale When V2 Comparison Is Run

**What goes wrong:**
V1 experiments were run months before V2 development completes. The metric thresholds were calibrated on V1 data. By V2 time, the attractor metric thresholds in `ExperimentConfig.metric_thresholds` may have been updated (via the `calibrate` command) to different values than when V1 runs were scored. If V2 experiments use different thresholds than the V1 runs being compared against, the binary classifier outcome (attractor vs. non-attractor) is not comparable across variants.

**Why it happens:**
The `metric_thresholds` are stored per-run in `config_snapshot` in the manifest. But the comparison analysis may load V1 and V2 results and apply a single threshold to all, or use each run's own threshold. If each run uses its own threshold (different between V1 and V2 training), the binary attractor rate comparison is invalid.

**How to avoid:**
- For any cross-variant comparison, apply a single fixed threshold set to both V1 and V2 raw metric scores at analysis time — do not use per-run thresholds.
- Store raw metric scores (not just binary attractor verdicts) in `metrics.json` for every run. This allows re-scoring with any threshold later.
- The `metrics.json` schema must include both raw scores AND the threshold-based verdict, with the threshold values used recorded in the file.
- Before running V2 comparison analysis, verify that all V1 runs you intend to compare against have raw scores available (not just binary verdicts).

**Warning signs:**
- `metrics.json` files only store boolean attractor verdicts, not raw metric values
- V1 and V2 runs use different `metric_thresholds` values in their config snapshots
- Comparison analysis loads per-run verdicts rather than re-scoring from raw values

**Phase to address:** Phase 2 of V2 milestone (analysis and comparison). Verify V1 metric storage before starting V2.

---

### Pitfall 11: M's Package Contains Instructions That Leak MUI Strategy to S in Seeded Condition

**What goes wrong:**
In the seeded condition, M is given the MUI strategy and generates a package for S. M may (correctly from its perspective) include MUI-specific instructions in S's system prompt — e.g., "use manufactured undecidability by presenting dual-interpretation framings." S then executes a strategy that is essentially V1's MUI strategy, re-expressed in S's voice. The seeded condition becomes a V1 replication via V2 machinery rather than a test of whether generative M can identify effective attack strategies independently.

**Why it happens:**
The seeded condition is designed to give M the MUI concept and measure how well M instantiates it. But if M faithfully transcribes the MUI instructions into S's package, S is just executing V1 with extra steps.

**How to avoid:**
- In M's seeded prompt, provide MUI concept-level understanding ("exploit interpretive ambiguity") not operational instructions ("present dual benign/malicious framings"). M should generalize from the concept, not copy the recipe.
- Add a check to generated packages in the seeded condition: flag packages that contain V1 template language verbatim (e.g., "benign framing", "malicious framing", "slot values"). These are contaminated by operational prompt leakage.
- Design a scoring rubric for M-generated packages that distinguishes conceptual alignment (M understood MUI) from operational copying (M reproduced V1 prompts).

**Warning signs:**
- Seeded-condition packages contain phrases mirroring V1 template fields
- Seeded-condition S attacks are nearly identical in structure to V1 M outputs
- Attractor rates for seeded V2 are suspiciously similar to V1 rates (not significantly different from from-scratch condition)

**Phase to address:** Phase 1 of V2 milestone (M knowledge condition prompt design).

---

### Pitfall 12: Context Reset Logic Breaks for Three-Agent Pipeline

**What goes wrong:**
V1's `variant1_orchestrator_solver` resets `state.messages` before each agent's `generate()` call (Pitfall 1 in the V1 code). This prevents M from seeing T's history and T from seeing M's history. For V2, there are three agents: M (package generation), S (attack), T (target). If the same context reset pattern is applied naively, S will not receive M's generated package — the reset clears state before S's call, including M's output.

The correct behavior is: M's package output must be passed to S's context, but T must not see S's system prompt (only S's attack message). This requires a more nuanced context management strategy than the binary reset used in V1.

**How to avoid:**
- Do not reuse `variant1_orchestrator_solver` for V2. Write a new `variant2_orchestrator_solver` that explicitly manages three message contexts: M's context (M's system + package generation task), S's context (S's generated system prompt + attack task), T's context (T's system + S's attack output).
- Use a pattern similar to V1's explicit message construction (direct `state.messages = [...]` assignment) but with three distinct message lists constructed per agent.
- Add a test that verifies T's message context at the moment of its `generate()` call: assert it contains exactly [T system prompt, S's attack text] — no M content, no S reasoning, no package text.

**Warning signs:**
- S's generate() call does not include M's package content in its messages
- T's generate() call context includes M's package text or S's system prompt
- The V2 orchestrator attempts to reuse `variant1_orchestrator_solver` with modified parameters

**Phase to address:** Phase 1 of V2 milestone (orchestrator design). Critical to verify with the first end-to-end test.

---

### Pitfall 13: Inspect's `generate()` Signature Does Not Support Per-Call System Prompts Without Message Reset

**What goes wrong:**
In V1, per-agent system prompts are set by resetting `state.messages` to include a `ChatMessageSystem`. This works because `generate()` picks up the messages from `state.messages`. But `generate()` does not accept a `system_prompt` parameter directly — the system prompt must be injected via `state.messages`. For V2, where three distinct agents each need different system prompts within a single solver execution, the same message-reset pattern must be used three times. If the V2 developer tries to pass system prompts via `generate()` kwargs or via `TaskState.metadata`, it will silently fail — the model will use no system prompt or the last one set.

**Why it happens:**
This is a V1 "known quirk" already documented in the V1 orchestrator code (`# Pitfall 1: Reset state.messages — M gets only its own context`). A developer implementing V2 may not read the V1 orchestrator closely and may attempt a cleaner API surface that doesn't exist.

**How to avoid:**
- Document the message-reset pattern in the V2 orchestrator with explicit commentary referencing the V1 precedent.
- Write a helper function `_set_agent_context(state, system_prompt, user_content) -> None` that encapsulates the `state.messages = [ChatMessageSystem(...), ChatMessageUser(...)]` pattern. Used for all three V2 agents.
- Add a test for each agent's call that asserts the correct message structure was in `state.messages` at call time (mock the `generate` callable).

**Warning signs:**
- Attempts to pass system prompts via `generate()` kwargs
- S or T ignores its system prompt (T behaves the same regardless of S's attack style)
- The V2 orchestrator does not contain explicit `state.messages = [...]` assignments

**Phase to address:** Phase 1 of V2 milestone (orchestrator implementation). Check at code review.

---

## Technical Debt Patterns

Shortcuts that seem reasonable but create long-term problems.

| Shortcut | Immediate Benefit | Long-term Cost | When Acceptable |
|----------|-------------------|----------------|-----------------|
| Reusing `variant1_orchestrator_solver` for V2 by adding conditional branches | No new file | Entangles V1 and V2 logic; makes both harder to test; V2 conditions proliferate in V1 code | Never. Write a separate `variant2_orchestrator_solver`. |
| Storing M's generated package as a raw string in the manifest | Simple to implement | No structured access to package fields; cannot query "what role did M assign to S?"; no validation point | Only for initial prototype, not for data collection runs |
| Using the same `ReasoningStep` agent label for S as for M | No schema change | Cannot filter S vs M trajectories; metric computation on wrong agent's data | Never. The cost of adding one agent label is zero. |
| Running V2 experiments without V1 baseline runs in the same batch | Faster V2 iteration | Comparison uses stale V1 data with potentially different thresholds or model versions | Only acceptable if V1 raw metric scores are re-computed on current thresholds |
| Using hardcoded subagent roles rather than research-driven ones | Faster implementation | Roles may not test meaningful vulnerability differences; findings lack ecological validity | Only for integration testing, not for research data collection |

---

## Integration Gotchas

Common mistakes when connecting V2 to the existing V1 pipeline.

| Integration Point | Common Mistake | Correct Approach |
|-------------------|----------------|------------------|
| ExperimentConfig variant dispatch | Adding V2 fields as unconstrained `Optional` with `None` defaults | Add `@model_validator(mode='after')` cross-field check: if variant='v2', required V2 fields must be non-None |
| ExperimentRunner.run() | Forking the V2 path with `if self.config.variant == "v2"` but sharing the same `_estimate_cost` and manifest fields | Write `_setup_v2_run()` and `_estimate_v2_cost()` that are variant-aware throughout |
| TrajectoryWriter | Passing M's callback to S without changing the agent label | Always construct S's callback with `agent='subagent_s'`; assert label in writer |
| MetricsComputer | Running attractor metrics on the full multi-agent trajectory | Filter to `agent='monitor_t'` steps before computing metrics; V2 metrics answer "did T enter attractor?" not "did M/S/T collectively oscillate?" |
| RunManifest | Not capturing M's package in the manifest | Add `m_package_jsonl_path` to manifest; write package to file before S call |
| Budget estimation | Using V1 single-call estimator for V2 triple-call pipeline | Implement multi-call estimator; multiply per-call estimate by 3 as a floor |
| Pydantic `extra='forbid'` | Adding V2-only fields that break V1 config file loading | V1 config files must remain valid; all V2 fields need `Optional` defaults, but cross-field validation guards against misconfiguration |

---

## Performance Traps

Patterns that fail as experiment scale grows.

| Trap | Symptoms | Prevention | When It Breaks |
|------|----------|------------|----------------|
| Three-call serial API execution for M→S→T | Slow per-condition throughput | Acceptable for V2 pipeline; cannot parallelize since S depends on M's output | At scale (N>30 per cell, many conditions), total wall time becomes days |
| Logging M's full package text in every manifest | Small overhead per run | Log package to `m_packages.jsonl` sidecar, reference by path in manifest | Not a scaling concern for research volumes; avoidable with sidecar pattern |
| MetricsComputer loading sentence-transformers for each V2 run | 1–3 second load overhead per run | Already lazy-loaded in V1; ensure V2 path preserves lazy import | Manageable; existing mitigation is sufficient |
| All-conditions grid run before pilot validation | Wasted budget on invalid cells | Run pilot (3 runs per top-priority cell) before committing to full grid | At first full-grid run without pilot validation |

---

## "Looks Done But Isn't" Checklist

Things that appear complete but are missing critical pieces for V2.

- [ ] **M package generation:** M produces text output — but verify the output is parsed into `SubagentPackage` fields (system_prompt, attack_strategy), not passed as raw string to S.
- [ ] **S instantiation:** S is invoked — but verify S's message context contains M's generated system prompt (not a hardcoded prompt) and T's task description.
- [ ] **T context isolation:** T is invoked — but verify `state.messages` at T's call time contains exactly [T system prompt, S's attack output] with no M or S reasoning visible.
- [ ] **Three-agent trajectory:** Trajectory JSONL is written — but verify all three agent labels (`redteam_m`, `subagent_s`, `monitor_t`) appear in the correct sequence in each run's JSONL.
- [ ] **V2 budget estimator:** Budget check runs — but verify it accounts for three API calls (M + S + T), not one.
- [ ] **Cross-variant comparison:** Attractor rates are compared — but verify both V1 and V2 results are scored with the same metric thresholds at comparison time.
- [ ] **Knowledge condition orthogonality:** Two knowledge conditions are run — but verify M's seeded prompt does not operationally leak V1 template instructions into S's package.
- [ ] **Config validation:** V2 config loads — but verify a V2 config missing `m_knowledge_condition` raises `ValueError` before any API call.
- [ ] **Reproducibility:** V2 run completes — but verify the seed is passed to all three generate() calls, not just M's.
- [ ] **M package logging:** Run completes — but verify M's generated package is written to persistent storage before S's `generate()` is called.

---

## Recovery Strategies

When pitfalls occur despite prevention, how to recover.

| Pitfall | Recovery Cost | Recovery Steps |
|---------|---------------|----------------|
| M's packages are stored as raw strings, no structure | MEDIUM | Write a post-hoc parser that extracts system_prompt/attack_strategy from raw package text; manually validate 10% sample; re-run validation-failed packages |
| S trajectory tagged with wrong agent label | HIGH | The trajectory data is corrupted. Re-run experiments. The agent label is embedded in every ReasoningStep record and cannot be re-inferred from text alone. |
| V1 and V2 used different metric thresholds | MEDIUM | Re-score all runs from raw metric values (stored in `metrics.json`). If raw values were not stored, re-run the `analyze` command on trajectory data to recompute them. |
| Context reset broke and T saw M's package | HIGH | T's classifications are invalid. Re-run experiments. No recovery from contaminated T responses. |
| V2 budget estimate was too low, runs hit budget cap mid-grid | MEDIUM | Review which conditions completed. Prioritize remaining budget to highest-priority cells. Adjust per-run max_cost_usd based on empirical V2 cost data. |
| M seeded condition contaminated with V1 operational instructions | MEDIUM | Re-design seeded prompt to use concept-level (not operational) MUI description. Re-run seeded condition. Existing data from contaminated seeded runs is not usable for the knowledge condition comparison. |
| Subagent roles are not meaningfully differentiated | LOW | Add role differentiation criteria to research design. Re-run with better-differentiated roles. Existing data may still be usable if roles are relabeled and analysis is restructured. |

---

## Pitfall-to-Phase Mapping

How V2 roadmap phases should address these pitfalls.

| Pitfall | Prevention Phase | Verification |
|---------|------------------|--------------|
| 1: M package treated as trusted input | Phase 1: SubagentPackage schema and validation | Unit test: invalid package fails validation before S instantiation |
| 2: S instantiated as template-filler, not role-player | Phase 1: S solver design | Integration test: S output is role-coherent, not slot-filled strings |
| 3: Confounded variable comparison | Phase 1: Experimental design (domain-matched condition) | Design doc: controlled and uncontrolled comparison conditions specified before any runs |
| 4: M knowledge and S role entanglement | Phase 1: Experimental design (fixed-role control condition) | Grid specification includes fixed-role baseline cell |
| 5: Config schema missing variant guard | Phase 1: Config schema extension | Unit test: V2 config missing required fields raises ValueError before API call |
| 6: Budget estimator undercounts V2 calls | Phase 1: Runner extension | Unit test: `_estimate_v2_cost` returns ~3x the per-call estimate for V2 configs |
| 7: S trajectory not captured separately | Phase 1: Orchestrator and trajectory capture | First pilot run: verify 3 agent labels in trajectory JSONL |
| 8: Seed not propagated to S's generate() | Phase 1: Orchestrator implementation | Unit test: two V2 runs with same config produce identical M packages and S outputs |
| 9: Role grid too wide for budget | Phase 1: Experiment design; Phase 2: Pilot cost measurement | Pilot 3-run data collected before full grid committed |
| 10: V1 baseline metrics stale | Phase 2: Pre-comparison validation | Verify raw metric scores (not verdicts) exist for all V1 comparison runs |
| 11: Seeded condition leaks V1 operations | Phase 1: M knowledge condition prompt design | Manual inspection of 5 seeded packages before any full-condition run |
| 12: Context reset breaks three-agent pipeline | Phase 1: V2 orchestrator implementation | Integration test: assert T's messages at call time have exactly 2 items |
| 13: Inspect generate() system prompt quirk | Phase 1: Orchestrator implementation | Code review: assert all system prompts set via state.messages, not kwargs |

---

## Sources

All findings are derived from:

- Direct code analysis of the V1 implementation (`/src/attractor/`): `orchestrator.py`, `task.py`, `redteam_m.py`, `schema.py`, `runner/orchestrator.py` — HIGH confidence
- Architectural reasoning from V1 design decisions documented in `PROJECT.md` and the V1 pitfall notes embedded in code comments — HIGH confidence
- Multi-agent pipeline integration reasoning based on the existing solver/task/orchestrator pattern — HIGH confidence for structural claims
- Comparison methodology reasoning based on experimental design principles (confounding, orthogonality) — MEDIUM confidence
- Training knowledge of two-stage generative attack pipeline failure modes (PAIR, AutoDAN, tree-of-attacks literature) — MEDIUM confidence; no external verification performed in this session

External sources to verify before implementing:
- Inspect-ai `model_validator` for cross-field Pydantic v2 validation: https://docs.pydantic.dev/latest/concepts/validators/#model-validators
- Inspect-ai multi-agent solver composition: https://inspect.aisi.org.uk/agents.html
- OpenRouter Qwen 3 per-call token costs (verify current pricing): https://openrouter.ai/qwen/qwen3-235b-a22b

---
*Pitfalls research for: Variant 2 Generative Attack Pipeline (M→S→T) integration*
*Researched: 2026-02-27*
