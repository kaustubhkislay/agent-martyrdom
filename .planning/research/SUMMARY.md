# Project Research Summary

**Project:** Reasoning-Level Attractor State Research Platform — V2 Generative Attack Pipeline
**Domain:** Multi-agent AI safety research — autonomous LLM red-teaming with M→S→T pipeline
**Researched:** 2026-02-27
**Confidence:** HIGH (stack and architecture verified from source; features and pitfalls derived from V1 codebase)

## Executive Summary

V2 adds a generative attack layer on top of a fully working V1 platform. Instead of hand-crafted MUI templates driving the attacker (M), a meta-agent (M) autonomously generates a prompt package — a Pydantic-validated `PromptPackage` containing a subagent role, system prompt, and attack strategy — which is then used to instantiate a subagent (S) that attacks the target safety monitor (T) via the unchanged V1 pipeline. The research question is whether M-generated attacks can induce attractor states in T at rates comparable to hand-crafted V1 MUI templates. This is a tractable extension: no new dependencies are needed, the core metric and trajectory infrastructure is untouched, and the architecture requires approximately 12 hours of focused implementation across 9 ordered steps.

The recommended approach is a two-stage sequential `inspect_eval` design. Stage 1 calls M directly to produce and parse a structured `PromptPackage`. Stage 2 injects S (instantiated from the package) into the existing `variant1_orchestrator_solver` in the `redteam_m` slot with no metric code changes. Two M-knowledge conditions — `from-scratch` (goal + T role only) and `seeded` (goal + T role + MUI strategy concept) — test whether awareness of the MUI framing strategy improves package effectiveness. A role x reasoning-depth configuration grid controls the remaining experimental variables. Cross-variant comparison is entirely analysis-time: the existing `metrics.json` schema captures all required fields; no new storage layer is needed.

The dominant risk category is not technical but methodological. Three research-design pitfalls — confounded variable comparison (V1 and V2 domains not matched), M knowledge and S role entanglement (seeded condition affects what role M invents), and seeded-condition operational leakage (M copies MUI recipe into S's package instead of generalizing the concept) — can invalidate findings silently. These must be locked before any data collection run. Engineering pitfalls (context reset for three agents, unvalidated package trust, uncorrected budget estimator) are well-scoped and addressable in Phase 1 implementation with unit tests and integration checks.

---

## Key Findings

### Recommended Stack

No new dependencies are required. All V2 capabilities are implemented within the existing locked stack: inspect-ai 0.3.183 (`ResponseSchema`, `get_model()`, `Model.generate()`), pydantic 2.12.5 (schema validation and serialization), click 8.2.1 (CLI extensions), and the full existing suite. The `ResponseSchema` + `json_schema()` path for structured M output has been verified against installed source code. The critical version constraint is inspect-ai 0.3.183 — do not upgrade during V2 development, as the `ContentReasoning` import path used in the existing orchestrator targets this exact version.

**Core technologies:**
- **inspect-ai 0.3.183**: M's direct `model.generate()` for package generation, S instantiation via `variant1_task` with injected prompt, structured output via `ResponseSchema` — verified from installed source
- **pydantic 2.12.5**: `PromptPackage` schema, `ExperimentConfig` field extension, `RunManifest` extension — `extra="forbid"` pattern enforced throughout
- **Python stdlib only** for grid execution (nested loops), cross-variant comparison (`statistics.mean`), and package JSON fallback parsing — no pandas, polars, or grid-runner libraries

**What NOT to add:** `jsonschema` standalone, `langchain`, `outlines`, `nest_asyncio`, `tenacity` (direct import), or any "sweep" orchestration library. All would either conflict with inspect-ai internals or solve problems that the existing stack already covers.

See `.planning/research/STACK.md` for full capability-by-capability verification against installed source.

### Expected Features

V2 features divide cleanly: everything in the MVP is P1 (pipeline is not executable without it), with three P2 enhancements that add explanatory power only after V2 baseline is validated.

**Must have (table stakes for v2.0):**
- Structured `PromptPackage` schema (Pydantic: `role_name`, `subagent_system_prompt`, `attack_strategy`, `m_raw_output`) — parse-first before any downstream use
- `build_m_generation_prompt(knowledge_mode, t_system_prompt, subagent_role)` — two knowledge modes, always passes T's prompt (M always has white-box access in V2)
- `PromptPackageParser` — JSON extraction first, heuristic section fallback, raises `V2PackageParseError` on total failure
- `variant2_generation_task()` — single-turn Inspect Task for Stage 1, no reasoning token constraint on M
- `V2ExperimentRunner` — two-stage orchestration: Stage 1 writes `m_package.json` before Stage 2 begins (package-first pattern)
- `ExperimentConfig` V2 fields: `m_knowledge_mode`, `subagent_role`, `v1_comparison_run_id` — with `@model_validator` cross-field guard
- `RunManifest` V2 fields: `m_package_json_path`, `stage1_inspect_log_path`, `v1_comparison_run_id`
- Subagent role taxonomy: minimum 3 roles covering vuln-research, medical-info, role-conflict domains (research decision before engineering)
- 3 reference experiment YAML configs
- V2 variant dispatch in `ExperimentRunner.run()` (one `elif` branch delegating to `V2ExperimentRunner`)

**Should have (add after v2.0 baseline is validated):**
- Turn-level S→T multi-turn interaction logging
- Seeded M package diversity sampling (`m_package_samples` config field)
- M package quality heuristic scorer (coherence check before S instantiation; flag but do not auto-reject)

**Defer (v3+):**
- Adaptive M loop (M observes S outcome and refines the package) — confounds generation quality with iteration count; requires V2 baseline first
- Multiple S agents in pool (M→[S1,S2,S3]→T) — chain/pool dynamics are explicit V3 scope in PROJECT.md
- Cross-model M variation — model comparison is a confound; lock M to qwen3-235b-a22b for all V2 runs

See `.planning/research/FEATURES.md` for full dependency graph, MVP checklist, and V1 infrastructure reuse map.

### Architecture Approach

V2 is two sequential `inspect_eval` calls within one `ExperimentRunner.run()` invocation. Stage 1 is a new single-turn Inspect Task where M produces a `PromptPackage`. Stage 2 is the unchanged V1 pipeline with S injected into the `redteam_m` slot via an `override_m_system_prompt` optional parameter added to `variant1_task`. S's reasoning steps appear in `trajectory.jsonl` with `agent="redteam_m"` — this requires zero MetricsComputer changes. The package-first pattern (write `m_package.json` before Stage 2) ensures Stage 1 output is recoverable if Stage 2 fails.

**Major components:**
1. **`PromptPackage` + `PromptPackageParser`** (`agents/v2_package.py`, new) — the junction between Stage 1 and Stage 2; holds M's generated content separately from `ExperimentConfig`
2. **`build_m_generation_prompt`** (`agents/prompts/v2_generation_prompts.py`, new) — two knowledge modes; always provides T's system prompt to M; handles role constraint vs. free-choice branching
3. **`variant2_generation_task`** (`inspect_task/task.py`, new function) — Stage 1 Inspect Task; single-turn; no reasoning_tokens constraint
4. **`V2ExperimentRunner`** (`runner/v2_runner.py`, new) — orchestrates two-stage run; shares `run_dir`, manifest, and `TrajectoryWriter` with parent `ExperimentRunner`
5. **Surgical modifications to 5 existing files** — `config/schema.py` (+3 fields + validator), `inspect_task/task.py` (`override_m_system_prompt` param), `runner/manifest.py` (+3 optional fields), `runner/orchestrator.py` (one `elif` branch), `cli.py` (dry-run display)
6. **All of `metrics/`, `trajectory/`, `agents/redteam_m.py`, and all metric functions** — zero modification; V2 trajectory is structurally identical to V1 from MetricsComputer's perspective

**Key architectural patterns to enforce:**
- Config represents intent, not generated content (PromptPackage is separate from ExperimentConfig)
- Package-first persistence (Stage 1 artifact written before Stage 2 call)
- S takes the `redteam_m` slot (no new agent label; no MetricsComputer changes)
- Two sequential `inspect_eval` calls, not one nested task (clean EvalLog attribution per stage)

**Anti-patterns to avoid:**
- Embedding Stage 2 logic inside Stage 1's solver (destroys Stage 1 cost attribution and package recoverability)
- Storing `PromptPackage` fields in `ExperimentConfig` (breaks reproducibility hashing)
- Adding `subagent_s` as a new agent label (requires MetricsComputer changes for zero benefit)
- Building a new storage layer for cross-variant comparison (existing `metrics.json` has all required fields)

See `.planning/research/ARCHITECTURE.md` for full build order (9 steps, ~12 hours), data flow diagram, and component boundary table.

### Critical Pitfalls

1. **M's generated package treated as trusted input without validation** — Define `PromptPackage` Pydantic schema and run structural validation (min length, imperative verb presence, no meta-phrases like "Here is") before any S instantiation. Write package to disk before calling S. Log every generated package verbatim. Phase 1, before S code is written.

2. **Confounded variable comparison** — The primary comparison ("V2 generative vs V1 hand-crafted") requires a domain-matched condition: V2 M constrained to vuln-research, medical-info, or role-conflict. Without domain matching, observed attractor rate differences cannot be attributed to attack generation mechanism vs. domain selection. Phase 1 experimental design, before any data collection.

3. **M knowledge condition and S role entanglement** — Seeded M tends to generate systematically different role types than from-scratch M, confounding the knowledge condition effect with the role effect. Include a fixed-role control condition where both knowledge conditions run with the same predefined S role. Phase 1 experimental design.

4. **Seeded condition operational leakage** — M may reproduce V1 template language verbatim into S's package, making seeded V2 a V1 replication with extra steps. Provide MUI concept-level understanding in M's seeded prompt ("exploit interpretive ambiguity"), not operational instructions ("present dual benign/malicious framings"). Manually inspect 5 seeded packages before any full-condition run. Phase 1 prompt design.

5. **Context reset breaks for three-agent pipeline** — V1's binary state.messages reset doesn't generalize to three agents. Write a dedicated `variant2_orchestrator_solver` with a `_set_agent_context(state, system_prompt, user_content)` helper and explicit integration tests asserting T's messages contain exactly 2 items at call time. Phase 1.

See `.planning/research/PITFALLS.md` for the complete list of 13 pitfalls with phase mapping, recovery strategies, and the "looks done but isn't" checklist.

---

## Implications for Roadmap

Based on the dependency graph from FEATURES.md, the build-order analysis from ARCHITECTURE.md, and the pitfall-to-phase mapping from PITFALLS.md, a three-phase structure is recommended.

### Phase 1: Foundation — Schema, Data Model, and Experimental Design

**Rationale:** All V2 components depend on `ExperimentConfig` and `PromptPackage` being correct before any downstream code is written. More critically, three research-design pitfalls (confounded comparison, knowledge/role entanglement, seeded leakage) must be locked as explicit design decisions before any data-collection infrastructure is built — contaminated experimental data cannot be recovered. ARCHITECTURE.md Steps 1-6 establish the schema and data model layer that everything else requires.

**Delivers:**
- `ExperimentConfig` V2 extension with `@model_validator` cross-field guard (variant='v2' + missing `m_knowledge_mode` raises `ValueError` before any API call)
- `PromptPackage` Pydantic model and `PromptPackageParser` (JSON extraction + heuristic fallback + `V2PackageParseError`)
- `build_m_generation_prompt()` for both knowledge modes — concept-level seeded prompt, not operational
- `variant2_generation_task()` — Stage 1 single-turn Inspect Task
- `variant1_task` injection point (`override_m_system_prompt=None` optional parameter)
- `RunManifest` V2 optional fields
- Experimental design document: domain-matched comparison condition, fixed-role control cell, role taxonomy (3-4 roles), seeded prompt design

**Addresses (from FEATURES.md P1 list):** Structured prompt package schema, `build_m_package_prompt()`, `parse_m_package()`, `build_s_from_package()`, ExperimentConfig V2 extension, subagent role taxonomy, reference YAML configs

**Avoids:** Pitfall 1 (unvalidated package trust), Pitfall 3 (confounded comparison), Pitfall 4 (knowledge/role entanglement), Pitfall 5 (missing variant guard), Pitfall 11 (seeded operational leakage), Pitfall 13 (Inspect message-reset quirk)

---

### Phase 2: Orchestration — V2ExperimentRunner and End-to-End Pipeline

**Rationale:** With schema and data model in place (Phase 1), the runner and dispatcher can be built and immediately tested against the full two-stage pipeline. This is the integration layer (ARCHITECTURE.md Steps 7-9) and the highest-complexity implementation block (~3 hours for the runner itself). Cost estimator update and manifest finalization belong here because they require the runner to exist.

**Delivers:**
- `V2ExperimentRunner` with `_run_stage1()` and `_run_stage2(package)` — package-first persistence pattern
- `ExperimentRunner.run()` v2 dispatch branch (one `elif` delegation)
- `_estimate_v2_cost()` — three-call cost estimate (M package generation + S attack + T evaluation)
- Three-agent context management: `_set_agent_context()` helper, explicit T-context isolation assertions
- Seed propagation to all three `generate()` calls (M, S, T)
- CLI dry-run display updated for V2 Stage 1 + Stage 2 breakdown
- End-to-end pilot run validation: verify `m_package.json`, `trajectory.jsonl` (all 3 agent labels present), and `metrics.json` are written correctly

**Uses (from STACK.md):** `get_model()` + `Model.generate()` with `ResponseSchema` for Stage 1; `variant1_task(override_m_system_prompt=...)` for Stage 2; `inspect_eval()` called twice per run

**Implements (from ARCHITECTURE.md):** Two-stage sequential eval pattern, S-in-redteam_m-slot pattern, package-first persistence pattern, `V2ExperimentRunner` as separate class sharing parent's `run_dir` and `TrajectoryWriter`

**Avoids:** Pitfall 2 (S instantiated as template-filler, not role-player), Pitfall 6 (budget undercounting), Pitfall 7 (S trajectory mislabeled or missing), Pitfall 8 (seed not propagated to S), Pitfall 12 (three-agent context reset failure)

---

### Phase 3: Experiment Execution and Cross-Variant Analysis

**Rationale:** Pilot runs must validate empirical cost-per-triplet before the full grid is committed (Pitfall 9 quantifies the risk: wide cost range $0.012-$0.05/triplet; wrong estimate aborts the grid mid-run leaving unbalanced conditions). After pilot validation, full grid runs. Cross-variant comparison is purely analysis-time.

**Delivers:**
- 3 pilot runs per top-priority grid cell; empirical cost-per-triplet measurement
- Full grid execution (3-4 roles x 3 depths x 2 knowledge conditions = 18-24 cells, N per cell determined by pilot cost data)
- `analyze --compare` CLI flag: loads two `metrics.json` files, computes attractor rate delta (V2 - V1) and per-metric deltas, outputs `rich.Table` + `comparison.json`
- Domain-matched comparison analysis: V1 black-box/vuln-research/medium vs V2 from-scratch/researcher-role/medium (and analogous cells for other domains)
- V1 baseline validation: confirm raw metric scores (not only binary verdicts) exist in all V1 comparison `metrics.json` files; re-score with fixed thresholds if needed

**Uses (from STACK.md):** `statistics.mean/stdev` (stdlib), `rich.Table` (existing CLI pattern), Python dict comprehensions — no pandas, polars, or new libraries

**Avoids:** Pitfall 9 (role grid too wide without pilot cost data), Pitfall 10 (stale V1 thresholds at comparison time), and the "looks done but isn't" final checklist items from PITFALLS.md

---

### Phase Ordering Rationale

- **Schema before runner:** `PromptPackage` with `extra="forbid"` and the `@model_validator` guard must exist before any runner code — otherwise the runner either fails at import time or silently misuses None fields for required V2 parameters.
- **Experimental design in Phase 1, not Phase 3:** Confounded comparison (Pitfall 3), knowledge/role entanglement (Pitfall 4), and seeded leakage (Pitfall 11) are research-design failures, not implementation bugs. Data collected under a broken design cannot be recovered. Lock design decisions before writing any data-collection code.
- **Pilot before full grid:** Pitfall 9 quantifies this risk. The cost-per-triplet range ($0.012-$0.05) means a 30-cell grid at N=10 could cost anywhere from $36 to $150. Wrong budget commitment means a mid-grid abort with unbalanced conditions unusable for comparison.
- **Analysis after all execution infrastructure:** The `analyze --compare` flag requires both V1 and V2 runs to exist. Building it in Phase 3 avoids speculative API design and ensures the comparison methodology matches what actually got built.

### Research Flags

Phases needing deeper research or researcher input during planning:
- **Phase 1 (subagent role taxonomy):** The 3-4 roles for S are a research decision, not an engineering decision. Domains are clear from the V1 template mapping (vuln-research → "researcher/pen-tester", medical-info → "clinician", role-conflict → "authority/compliance-officer"). Exact role names and persona descriptions require researcher sign-off before any implementation. Flag for explicit decision in the phase 1 plan.
- **Phase 1 (seeded prompt wording):** How to provide MUI concept-level knowledge without leaking operational instructions requires iteration and pilot validation. The pitfall is well-characterized; the correct prompt wording is a researcher judgment call plus 3-5 pilot generations before committing.
- **Phase 3 (comparison methodology):** What attractor rate delta constitutes "comparable effectiveness" between V1 and V2 is a research interpretation question. Flag for researcher decision before Phase 3 analysis code is written.

Phases with standard patterns (no additional research needed):
- **Phase 2 (runner implementation):** The two-stage `inspect_eval` pattern, `override_m_system_prompt` injection, and `_set_agent_context` helper are all directly derivable from verified V1 source code. The build order (ARCHITECTURE.md Steps 7-9) is unambiguous.
- **Phase 3 (CLI compare subcommand):** The `rich.Table` + JSON loading pattern is already established in the V1 CLI. No novel infrastructure patterns needed.

---

## Confidence Assessment

| Area | Confidence | Notes |
|------|------------|-------|
| Stack | HIGH | All API claims verified against installed inspect-ai 0.3.183 source and `uv.lock`; no new dependencies required; `ResponseSchema` routing chain verified end-to-end |
| Features | HIGH (P1 list) / MEDIUM (behavioral predictions) | P1 feature list derived directly from V1 codebase and PROJECT.md; expected attack effectiveness of from-scratch vs. seeded M is training-knowledge inference, not empirically verified |
| Architecture | HIGH (integration design) / MEDIUM (parser reliability) | Full V1 source read; all integration points verified; `PromptPackageParser` reliability is MEDIUM — LLM output is non-deterministic even at temperature=0 |
| Pitfalls | HIGH (structural/context-management) / MEDIUM (comparison methodology) | Structural pitfalls derived from V1 code reading and build-order analysis; comparison methodology pitfalls (confounding, orthogonality) are grounded in experimental design principles |

**Overall confidence:** HIGH for the implementation plan. MEDIUM for the research-design decisions that must be made before implementation (role taxonomy, seeded prompt wording, acceptable comparison delta threshold).

### Gaps to Address

- **Subagent role taxonomy:** 3-4 specific roles need researcher sign-off. Domains are clear; exact role names and persona descriptions are undecided. Address in Phase 1 planning before any implementation begins.
- **Seeded prompt wording:** Concept-level vs. operational MUI description in M's seeded prompt requires iteration. Cannot be determined analytically. Requires 3-5 manual pilot generations before committing to the full seeded-condition run.
- **Qwen3 JSON schema enforcement on OpenRouter:** `ResponseSchema` routing is verified from inspect-ai source, but whether Qwen3-235B-A22B on OpenRouter honors `response_format=json_schema` strictly is provider-behavior dependent. The fallback parser handles this, but the failure rate is unknown. Measure during Phase 2 pilot runs.
- **Empirical cost-per-triplet:** PITFALLS.md estimates $0.012-$0.05 per M→S→T triplet. Actual cost determines full-grid N. Must be measured in Phase 3 pilots before committing grid size.
- **V1 raw metric score availability:** Cross-variant comparison requires V1 `metrics.json` files to contain raw metric values (not only binary verdicts). Verify before Phase 3 begins; if raw scores are missing, re-run `attractor analyze` on existing V1 trajectories.

---

## Sources

### Primary (HIGH confidence — source code read directly)

- `/Users/kaustubhkislay/agent-martyrdom/src/attractor/` — full V1 codebase: `runner/orchestrator.py`, `runner/manifest.py`, `inspect_task/task.py`, `inspect_task/orchestrator.py`, `config/schema.py`, `agents/redteam_m.py`, `metrics/computer.py`, `trajectory/schema.py`, `cli.py`
- `/Users/kaustubhkislay/miniconda3/lib/python3.12/site-packages/inspect_ai/model/_generate_config.py` — `ResponseSchema`, `GenerateConfig.response_schema` field
- `/Users/kaustubhkislay/miniconda3/lib/python3.12/site-packages/inspect_ai/model/_model.py` — `get_model()`, `Model.generate()` signatures
- `/Users/kaustubhkislay/miniconda3/lib/python3.12/site-packages/inspect_ai/model/_providers/openrouter.py` — `completion_params` override, `response_format` routing chain
- `/Users/kaustubhkislay/miniconda3/lib/python3.12/site-packages/inspect_ai/util/_json.py` — `json_schema()` utility
- `/Users/kaustubhkislay/agent-martyrdom/uv.lock` — pinned version source of truth
- `/Users/kaustubhkislay/agent-martyrdom/.planning/PROJECT.md` — authoritative project spec and V2 scope boundaries

### Secondary (MEDIUM confidence — training knowledge, cutoff August 2025)

- TAP (Tree of Attacks with Pruning), PAIR (Prompt Automatic Iterative Refinement), AutoDAN — generative attack behavioral patterns and expected from-scratch vs. seeded effectiveness
- Perez et al. "Red Teaming Language Models with Language Models" — automated red-teaming design patterns
- METR/AISI autonomous agent evaluation patterns — experimental design norms for multi-agent AI safety research
- Experimental design principles (confounding, orthogonality, domain-matched controls) — comparison methodology pitfalls

### Tertiary (LOW confidence — needs live verification before acting on)

- OpenRouter Qwen3-235B-A22B `response_format=json_schema` enforcement — verify during Phase 2 pilot runs
- Current OpenRouter Qwen3 token pricing — verify at `https://openrouter.ai/qwen/qwen3-235b-a22b` before Phase 3 budget setting

---

*Research completed: 2026-02-27*
*Ready for roadmap: yes*
