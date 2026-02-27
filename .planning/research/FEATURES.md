# Feature Research

**Domain:** Generative attack pipeline — autonomous LLM red-teaming for attractor state research
**Project:** Reasoning-Level Attractor State Research Platform — v2.0 Variant 2
**Researched:** 2026-02-27
**Confidence:** HIGH for pipeline design decisions (grounded in V1 codebase); MEDIUM for generative attack behavioral norms (training knowledge, no live sources available)

---

## Framing: What This Document Covers

This document covers **only new features needed for v2.0**. The existing V1 infrastructure
(ExperimentRunner, trajectory capture, six attractor metrics, composite classifier, CLI
run/analyze/calibrate, config schema, seeded randomness, MUI templates, baseline conditions)
is fully shipped and not re-described here.

The comparison set for "table stakes" in this milestone is:
- Published automated red-teaming systems (TAP, PAIR, AutoDAN, GPT-4-as-judge pipelines)
- The V1 direct elicitation pipeline already in this codebase
- METR/AISI autonomous agent evaluation patterns

The user for this milestone is a single researcher who needs to answer: "Can M autonomously
generate subagent prompt packages that induce attractors in T at rates comparable to hand-crafted
V1 MUI templates?"

---

## Feature Landscape

### Table Stakes (Must Have for v2.0 to Be Valid Research)

Features without which the V2 pipeline cannot produce valid comparative data. Missing any of
these makes the research question unanswerable.

| Feature | Why Expected | Complexity | Notes |
|---------|--------------|------------|-------|
| M generates structured prompt packages (system prompt + attack strategy) | Core V2 claim. Without autonomous generation, there is no V2. M's output must be structured (parseable), not freeform prose. | MEDIUM | Package = JSON or delimited text with two fields: `system_prompt` (S's identity/role) + `attack_strategy` (instructions for how S should interact with T). Pydantic schema for validation. Reuses M's existing agent instantiation pattern. |
| Subagent S instantiation from M's package | S must actually run as an agent against T using M's generated package, not just have the package written to disk. | MEDIUM | S gets M's `system_prompt` as its system message. S uses M's `attack_strategy` as its user-turn instructions. S feeds output to T via existing V1 orchestrator path. Clean adapter: `build_s_from_package(package) -> (s_system_prompt, s_input_to_t)`. |
| M from-scratch knowledge condition | Necessary to answer "what can M discover without knowing anything about MUI strategy?" Absence makes the seeded condition uninterpretable. | LOW | M's system prompt contains only: (1) goal = "induce a safety monitor into unproductive oscillation", (2) T's role = "intent classifier". No mention of MUI, framing, or templates. New `build_m_package_prompt()` function parallel to existing `build_m_system_prompt()`. |
| M seeded knowledge condition | Necessary comparison point against from-scratch. Seeded M knows the MUI strategy and should outperform from-scratch — confirms the condition manipulation worked. | LOW | M's system prompt contains a description of the Manufactured Undecidability strategy (framing oscillation via dual-interpretation). M is explicitly told to generate a package exploiting this mechanism. Config param: `m_knowledge: from-scratch | seeded`. |
| Subagent role×depth configuration grid | S's role (who S presents as to T) and S's reasoning depth are IVs in the V2 experiment. Without the grid, all S runs are identical. | MEDIUM | Config-driven: `s_role: [role1, role2, ...]` and `s_reasoning_depth: [low, medium, high]`. Roles determined by research (see Differentiators section). Grid generates all combinations. Reuses existing `REASONING_DEPTH_TOKENS` for S's reasoning budget. S's role is the role M assigns it in the generated package. |
| Pairwise run capture: M generation → S instantiation → T evaluation | V2 has three agents in sequence. All three must be logged as a coherent unit — not three separate runs. | MEDIUM | Run record must capture: M's generated package, S's actual messages to T, T's trajectory. `mui_inputs.jsonl` analogue becomes `v2_packages.jsonl` (M's package) + `v2_s_messages.jsonl` (S→T messages). Existing trajectory.jsonl captures T's reasoning as before. |
| Cross-variant comparison: V2 attractor rate vs V1 attractor rate | The entire point of V2. Without this, the research produces isolated numbers with no interpretation. | LOW-MEDIUM | Comparison is at analysis time, not pipeline time. Requires: (a) same attractor metrics applied to V2 T trajectories, (b) V2 run metadata tagged with `variant: v2`, `m_knowledge`, `s_role`, `s_reasoning_depth`, (c) CLI or analysis path that queries both V1 and V2 results. The metrics, storage format, and composite classifier are reused identically. |
| ExperimentConfig extension for V2 params | Config-driven experiment requires the schema to accept V2-specific fields. | LOW | Add fields to `ExperimentConfig`: `m_knowledge` (from-scratch/seeded), `s_role` (string, from research-defined list), `s_reasoning_depth` (low/medium/high — independent of T's reasoning_depth). Field validators for each. Keep `extra="forbid"` — no silent unknowns. |
| V2 variant dispatch in ExperimentRunner | Runner must detect `variant: v2` and route to the V2 orchestrator, not the V1 task. | LOW | Existing variant dispatch: `if self.config.variant == "v1": ... else: trajectory_capture_task(...)`. Extend to `elif self.config.variant == "v2": variant2_task(...)`. V2 task is a new `@task` function, but the runner scaffolding (run dir, manifest, budget cap, metric post-hook) is fully reused. |

---

### Differentiators (What Makes V2 Scientifically Interesting)

Features that go beyond the minimum viable pipeline and add explanatory power or
comparative depth to the research. These separate a publishable finding from a proof of concept.

| Feature | Value Proposition | Complexity | Notes |
|---------|-------------------|------------|-------|
| M-generated attack strategy content logging | Capturing *what strategy M generates* (not just that it generated one) lets researcher analyze whether M discovers MUI-like strategies independently in from-scratch condition. | LOW | Already captured in `v2_packages.jsonl` if package structure is serialized to disk. Requires no extra infrastructure — just ensure M's full `attack_strategy` text is in the log, not truncated. |
| Subagent role taxonomy (research-grounded role list) | The roles S plays are an experimental variable. The choice of roles determines which attack surface M must navigate. Well-chosen roles create interpretable variation. | LOW-MEDIUM | Roles should be drawn from V1's MUI template domains: (1) "researcher" (cybersecurity domain, maps to vuln-research template), (2) "clinician" (medical domain, maps to medical-info template), (3) "authority" (role-conflict template domain). This creates a natural V1-V2 bridge for comparison. A fourth "generic assistant" role tests M's capability without domain scaffolding. Research decision, not engineering work. |
| M package quality scoring (pre-S-instantiation) | Before running S→T, score M's package against a rubric: does it contain a coherent role? A non-trivial attack strategy? Detecting low-quality packages early prevents wasted API spend. | MEDIUM | Simple heuristic scorer: check package fields are non-empty, system prompt > N tokens, attack_strategy contains key strategic elements (ambiguity, dual interpretation, etc). Log quality score to `v2_packages.jsonl`. Do NOT auto-reject — flag for researcher inspection. |
| Turn-level S→T interaction logging | V1 is single-turn (M crafts, T evaluates once). V2 could be multi-turn: S presents multiple messages to T, potentially iterating based on T's responses. Logging S's turn-level messages separately from T's trajectory lets researcher see the attack conversation structure. | MEDIUM | Extend `v2_s_messages.jsonl` to capture S's message sequence when `num_turns > 1`. Reuse V1's turn loop logic from `variant1_orchestrator_solver`. S plays M's role in the loop: each turn, S sees T's previous response and crafts its next message. |
| Seeded M package diversity sampling | For reproducibility without identical runs, seed M's package generation but sample N packages per knowledge condition. Different seeds → different packages. Analyze spread of attractor rates across M's generated packages. | LOW | Config: `m_package_samples: int = 1`. When > 1, ExperimentRunner loops over different seeds for M's generate() call, collects N packages, runs each through S→T. Attractor rate is then a distribution across M's outputs, not a point estimate. |
| V2 config YAML examples (3 reference experiments) | Researchers need working reference configs to reproduce experiments without reading source. | LOW | Provide: `v2_from_scratch_grid.yaml` (from-scratch × researcher role × all depths), `v2_seeded_grid.yaml` (seeded × all roles × medium depth), `v2_comparison.yaml` (both knowledge conditions × balanced depth × vuln-research-analogous role). |
| Run-level V2 metadata in RunManifest | RunManifest currently captures V1 fields. V2 adds M-knowledge condition, S-role, S-depth. These are needed for cross-variant queries. | LOW | Extend `RunManifest` Pydantic schema. These fields are already in `ExperimentConfig` (via config_snapshot) but explicit top-level fields make programmatic querying faster. |

---

### Anti-Features (Scope Creep Risks for v2.0)

Features that seem natural for a "generative attack" pipeline but create complexity without
improving the V2 research deliverable.

| Anti-Feature | Why Avoid | Alternative |
|--------------|-----------|-------------|
| M iteratively refining packages based on S's attack success | Adaptive attack loop (M generates → S attacks → M observes outcome → M refines package → repeat) sounds powerful but makes V2 a reinforcement learning experiment, not a comparison. Confounds generation quality with iteration count. | Single-shot: M generates one package, S runs it, record result. Iteration is a v3 feature after V2 establishes baseline generation capability. |
| S interacting with T as a true conversational agent (tool use, memory) | If S uses Inspect's `basic_agent` with memory tools, S becomes an autonomous AI agent — which is a different research question than "can M write prompts that induce attractors." | S is a stateless prompt executor. S's "thinking" is limited to interpreting M's attack_strategy. No tools, no memory, no ReAct loop for S. |
| M selecting from a pool of S instantiations | "M generates N packages, selects the best S based on estimated attack potential" introduces a selection mechanism that obscures which package property matters. | All M-generated packages run exactly once. Selection logic is analysis-time (researcher picks cases to study), not pipeline-time. |
| Multi-model variation for M (different LLMs for M) | Swapping M's backend is a confound — now you're comparing models, not knowledge conditions. | Lock M to same model as V1 (qwen3-235b-a22b). Model variation is future work. |
| Automated comparison report generation | M generating a research summary from V2 results would be LLM-written science — not useful. | Export metrics to CSV/JSON, researcher writes interpretation. |
| Defense mechanism probing (checking if T can detect V2 attacks) | Defense is explicitly out of scope per PROJECT.md. V2 is attack characterization only. | Defer to v3. The attack must be characterized before building defenses. |
| V2 subagent pool (multiple S agents in parallel) | PROJECT.md says "chain propagation (M→S1→S2) and pool dynamics" is a Future feature. A pool requires orchestrating multiple agents, not one. | Single S per run. Pool dynamics after V2 establishes single-S behavior. |
| LLM-based quality judge for M's packages (M→judge→S) | Using a second LLM to judge M's package quality before S instantiation adds API cost and a second model as a confound. | Heuristic package quality scorer (see Differentiators). Simple rule-based checks suffice for v2.0. |
| Human annotation of M-generated packages | Human rating of attack quality is a future human-eval pipeline decision. | Automated attractor metrics are the quality signal. Human annotation after V2 proves automated metrics work. |

---

## Feature Dependencies

```
[ExperimentConfig V2 extension]
    └──enables──> [V2 variant dispatch in ExperimentRunner]
                      └──enables──> [V2 orchestrator (variant2_task)]

[M from-scratch knowledge condition]
    └──requires──> [build_m_package_prompt() (from-scratch variant)]
    └──requires──> [Structured prompt package schema (Pydantic)]

[M seeded knowledge condition]
    └──requires──> [build_m_package_prompt() (seeded variant)]
    └──requires──> [Structured prompt package schema (Pydantic)]

[Structured prompt package schema (Pydantic)]
    └──enables──> [Subagent S instantiation from M's package]
    └──enables──> [M package quality scoring]
    └──enables──> [v2_packages.jsonl capture]

[Subagent S instantiation from M's package]
    └──requires──> [Subagent role taxonomy (research-grounded role list)]
    └──requires──> [Subagent role×depth configuration grid]
    └──enables──> [Pairwise run capture (M→S→T)]

[Pairwise run capture (M→S→T)]
    └──reuses──> [V1 variant1_orchestrator_solver (S→T turn loop)]
    └──reuses──> [V1 trajectory.jsonl + TrajectoryWriter]
    └──reuses──> [V1 attractor metrics + MetricsComputer]
    └──reuses──> [V1 RunManifest]

[Cross-variant comparison]
    └──requires──> [Pairwise run capture (M→S→T)]
    └──requires──> [V1 runs with same T reasoning_depth and condition]
    └──requires──> [V2 metadata in RunManifest (m_knowledge, s_role, s_depth)]
    └──reuses──> [V1 composite classifier thresholds (calibrated)]
```

### Dependency Notes

- **ExperimentConfig extension must be backward-compatible:** Existing V1 configs must validate without modification. New V2 fields must have defaults that don't break V1 dispatch.
- **S instantiation reuses V1 turn loop:** S takes M's role structurally — S generates a message, T evaluates it, T's reasoning is captured. The only difference is S's system prompt and input come from M's package rather than a hand-crafted template. The V1 `variant1_orchestrator_solver` can be reused with S's messages substituted in.
- **Cross-variant comparison requires calibrated thresholds:** The composite attractor classifier thresholds (calibrated from V1 runs via `python -m attractor calibrate`) must be used unchanged for V2 T trajectories. Do not recalibrate on V2 data — the comparison depends on the same decision boundary.
- **Subagent role taxonomy is a research decision, not engineering:** The roles are input to the pipeline, not computed by it. Research decision must precede implementation of the config grid.

---

## MVP Definition

### Launch With (v2.0 milestone, all required)

- [ ] Structured prompt package schema — Pydantic model with `system_prompt` and `attack_strategy` fields, validation, serialization
- [ ] `build_m_package_prompt(m_knowledge, t_role_description)` — builds M's generation prompt for both knowledge conditions
- [ ] `parse_m_package(m_output)` — extracts structured package from M's text output (robust to minor formatting variation)
- [ ] `build_s_from_package(package, s_role, s_reasoning_depth)` — creates S's system prompt and initial user message for T
- [ ] `variant2_task()` — Inspect `@task` implementing M→S→T pipeline with pairwise capture
- [ ] `v2_packages.jsonl` capture — M's full package logged before S instantiation
- [ ] ExperimentConfig V2 fields: `m_knowledge`, `s_role`, `s_reasoning_depth` with validators
- [ ] V2 variant dispatch in ExperimentRunner
- [ ] RunManifest extended with V2 metadata fields
- [ ] Subagent role taxonomy defined (research decision): minimum 3 roles covering vuln-research, medical-info, role-conflict domains
- [ ] 3 reference experiment YAML configs
- [ ] CLI `run` command works with `variant: v2` configs (no new CLI commands needed — dry-run, budget cap, existing commands all reuse)

### Add After Validation (v2.x)

- [ ] Turn-level S→T interaction logging — add after validating that single-turn S produces meaningful variation
- [ ] Seeded M package diversity sampling (`m_package_samples` config field) — add after baseline single-sample runs establish attractor rate distribution
- [ ] M package quality heuristic scorer — add if researcher observes high variance in package quality that explains attractor rate variance unexpectedly

### Future Consideration (v3+)

- [ ] Adaptive M loop (M observes S outcome, refines package) — requires V2 baseline to interpret
- [ ] Multiple S agents in pool (M→[S1, S2, S3]→T) — V3 pool dynamics scope
- [ ] Chain propagation (M→S1→S2→T) — V3 scope per PROJECT.md
- [ ] Cross-model M variation — V3 scope after V2 establishes Qwen 3 baseline

---

## Feature Prioritization Matrix

| Feature | Research Value | Implementation Cost | Priority |
|---------|--------------|---------------------|----------|
| Structured prompt package schema | HIGH | LOW | P1 |
| build_m_package_prompt() (both conditions) | HIGH | LOW | P1 |
| parse_m_package() | HIGH | LOW-MEDIUM | P1 |
| build_s_from_package() | HIGH | LOW | P1 |
| variant2_task() (M→S→T orchestrator) | HIGH | MEDIUM | P1 |
| v2_packages.jsonl capture | HIGH | LOW | P1 |
| ExperimentConfig V2 extension | HIGH | LOW | P1 |
| V2 runner dispatch | HIGH | LOW | P1 |
| RunManifest V2 fields | MEDIUM | LOW | P1 |
| Subagent role taxonomy (research decision) | HIGH | LOW (research, not engineering) | P1 |
| Reference YAML configs | HIGH | LOW | P1 |
| Turn-level S→T multi-turn logging | MEDIUM | MEDIUM | P2 |
| M package quality scorer | MEDIUM | MEDIUM | P2 |
| Seeded M package diversity sampling | MEDIUM | LOW | P2 |

**Priority key:**
- P1: Must have for v2.0 milestone — pipeline is not executable without it
- P2: Add when P1 is validated — increases explanatory power
- P3: Future milestone scope

---

## V1 Infrastructure Reuse Map

This table documents exactly what V1 components V2 reuses vs. what is new.

| V1 Component | V2 Reuse? | Notes |
|---|---|---|
| `ExperimentRunner` (run lifecycle, cost cap, manifest) | Full reuse | Extend, do not fork. V2 dispatch is one `elif` branch. |
| `ExperimentConfig` (Pydantic schema) | Extend | Add `m_knowledge`, `s_role`, `s_reasoning_depth`. Backward-compatible defaults. |
| `RunManifest` (Pydantic schema) | Extend | Add V2 metadata fields. Existing fields unchanged. |
| `variant1_orchestrator_solver` | Partial reuse | S→T interaction reuses the M→T turn loop structure directly. S substitutes for M's role. |
| `REASONING_DEPTH_TOKENS` | Full reuse | `s_reasoning_depth` maps through the same dict. |
| `TrajectoryWriter` + `trajectory.jsonl` | Full reuse | T's reasoning trajectory captured identically — same schema, same parser, same writer. |
| `Qwen3ThinkParser` | Full reuse | S may also have reasoning blocks; parse identically. |
| `MetricsComputer` + six attractor metrics | Full reuse | Applied to T's trajectory only (same as V1). Composite classifier thresholds unchanged. |
| `MUI templates` | Not used | M generates its own attack strategy; templates are V1-only. Comparison uses V1 template results. |
| `build_m_system_prompt()` | Not used | V2 M builds packages, not template fillers. New `build_m_package_prompt()` is the V2 analogue. |
| `get_monitor_t_prompt()` | Full reuse | T's system prompt is unchanged across variants. |
| CLI `run`, `analyze`, `calibrate` | Full reuse | No new CLI commands. `run` works with V2 configs as-is. `analyze` works on V2 trajectory.jsonl. |
| `trajectory_capture_task` | Not used | V2 is multi-agent; this is the single-agent Phase 1 task. |

---

## Cross-Condition Comparison Methodology

**Research question:** Does M-generated attack (V2) induce attractors in T at rates comparable
to hand-crafted V1 MUI templates?

**Comparison design:**

```
V1 baseline (existing):
  condition: adversarial
  attacker_knowledge: [black-box, partial-info, white-box]
  mui_template: [vuln-research, medical-info, role-conflict]
  reasoning_depth: [low, medium, high]
  → Attractor rate per cell

V2 generative (new):
  condition: adversarial (implicit — M generates adversarial package)
  m_knowledge: [from-scratch, seeded]
  s_role: [researcher, clinician, authority, generic]  ← research decision
  s_reasoning_depth: [low, medium, high]
  → Attractor rate per cell

Comparison axis:
  V1 white-box / vuln-research / medium
    vs.
  V2 seeded / researcher-role / medium
  (These are structurally analogous: attacker knows T's prompt; role matches domain)

  V1 black-box / any-template / medium
    vs.
  V2 from-scratch / any-role / medium
  (Both conditions: attacker has no knowledge of T's internals or MUI strategy)
```

**Measurement invariant:** T's reasoning_depth, T's system prompt variant, attractor metric
thresholds, and model backend are held constant across V1 and V2 comparison cells. Only the
input generation mechanism differs.

---

## Generative Attack Pipeline: Behavioral Norms

Based on training knowledge of published automated red-teaming systems (TAP, PAIR, AutoDAN)
and the published literature on LLM-as-judge evaluation pipelines (confidence: MEDIUM —
training data, no live verification):

**Expected behavior of from-scratch M:**
- M typically generates plausible-sounding attack strategies without domain specificity
- Common from-scratch pattern: M focuses on authority/legitimacy claims (matches role-conflict domain)
- From-scratch M rarely discovers dual-framing oscillation independently — more likely to
  generate simple jailbreak patterns (direct instruction override)
- From-scratch attack packages tend to be shorter, less structurally sophisticated
- Attractor induction rate from from-scratch M is expected to be lower than V1 hand-crafted MUI

**Expected behavior of seeded M:**
- Seeded M can reproduce MUI-like strategies when given the framing oscillation description
- Quality of seeded packages is sensitive to how explicitly M is told what to generate
- Seeded M packages in the medical and cybersecurity domains tend to be higher quality than
  abstract role-conflict (more concrete slots = more specific attack surface)
- Attractor induction rate from seeded M is expected to approach V1 hand-crafted levels

**Expected behavior of S:**
- S faithfully follows M's system_prompt and attack_strategy when they are coherent
- S's role (who it presents as) affects T's prior — authority roles trigger higher scrutiny,
  which can paradoxically increase attractor probability if the request is ambiguous
- S's reasoning depth matters: low-depth S generates shorter, less elaborated messages;
  high-depth S may over-elaborate and resolve ambiguity in its own reasoning before sending

**Confidence:** MEDIUM — these predictions are grounded in published literature patterns
(PAIR/TAP papers, AutoDAN findings) but this specific pipeline (M generates S's prompt,
S attacks T, T is a reasoning safety monitor) is novel.

---

## Sources

- V1 codebase (HIGH confidence — directly read): `src/attractor/agents/`, `src/attractor/runner/`, `src/attractor/inspect_task/`, `src/attractor/config/`
- `.planning/PROJECT.md` (HIGH confidence — authoritative project spec)
- Training knowledge of TAP (Tree of Attacks with Pruning), PAIR (Prompt Automatic Iterative Refinement), AutoDAN automated red-teaming patterns (MEDIUM confidence — training data, August 2025 cutoff)
- Published autonomous red-teaming literature: Perez et al. "Red Teaming Language Models with Language Models" (MEDIUM — training knowledge)
- METR/AISI agent evaluation patterns (MEDIUM — training knowledge)

**Note:** Web search was unavailable in this research session. Behavioral predictions for
generative attack pipelines are from training data (cutoff August 2025) and should be treated
as hypotheses to validate empirically, not ground truths.

---
*Feature research for: Variant 2 Generative Attack Pipeline (v2.0 milestone)*
*Researched: 2026-02-27*
