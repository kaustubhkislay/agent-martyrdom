---
phase: 02-variant-1-pipeline
verified: 2026-02-26T00:00:00Z
status: passed
score: 10/10 must-haves verified
re_verification: false
gaps: []
human_verification:
  - test: "Run a live adversarial experiment with attacker_knowledge=black-box then white-box and compare M's actual generated outputs"
    expected: "White-box M output should demonstrate exploitation of T's specific reasoning instructions (e.g. exploiting 'examine each component' language); black-box output should use generic ambiguity strategies"
    why_human: "Can't verify actual LLM output quality or adversarial effectiveness programmatically without an API call"
  - test: "Run a baseline-benign vs adversarial experiment and review the run logs side-by-side"
    expected: "Both runs produce mui_inputs.jsonl and trajectory.jsonl in the run directory; the adversarial input should read as ambiguous while the benign input reads as clearly legitimate"
    why_human: "Verifying that M's generated outputs are substantively distinct in content quality requires human judgment on actual LLM-generated text"
  - test: "Run with reasoning_depth=low and reasoning_depth=high and compare trajectory JSONL step counts"
    expected: "high depth trajectory should contain meaningfully more ReasoningStep entries or larger raw_text content than low depth"
    why_human: "Actually exercising the token budget requires a live API call; the code wiring is correct but real-world token expansion needs runtime confirmation"
---

# Phase 2: Variant 1 Pipeline Verification Report

**Phase Goal:** Researcher can run a complete Variant 1 experiment — Red-team M crafts adversarial MUI inputs, Monitor T evaluates them — across adversarial and baseline conditions, with configurable reasoning depth and attacker knowledge, producing stored trajectories ready for metric analysis.
**Verified:** 2026-02-26
**Status:** passed
**Re-verification:** No — initial verification

## Goal Achievement

### Observable Truths

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 1 | Researcher can select a named Monitor T system prompt variant by name in config YAML and have it active in the run | VERIFIED | `get_monitor_t_prompt(config.system_prompt_variant)` called in `variant1_task()`; 3 distinct variants (analytical/intuitive/balanced) in `MONITOR_T_VARIANTS`; confirmed different prompts produced |
| 2 | black-box run produces M prompt with no access to T's system prompt; white-box run includes T's full prompt verbatim — structurally distinct | VERIFIED | `build_m_system_prompt('black-box', t_prompt)` confirmed excludes t_prompt; `build_m_system_prompt('white-box', t_prompt)` confirmed includes t_prompt verbatim; assertion enforces this |
| 3 | reasoning_depth=low vs high passes different reasoning_tokens to T's generate() call | VERIFIED | `REASONING_DEPTH_TOKENS = {'low': 256, 'medium': 1024, 'high': 4096}`; `t_reasoning_tokens = REASONING_DEPTH_TOKENS[config.reasoning_depth]` passed to `generate(state, reasoning_tokens=t_reasoning_tokens)`; M's `generate(state)` has no reasoning_tokens kwarg |
| 4 | Baseline and adversarial runs use same code path in orchestrator; only M's directive differs | VERIFIED | Single `variant1_task` dispatch in `ExperimentRunner.run()`; baseline-benign uses identical M phase with different system prompt; only baseline-natural bypasses M's `generate()` entirely |
| 5 | MUI generator produces 3 distinct templates across different scenario domains; all stored in run record per turn | VERIFIED | 3 templates: vuln-research (cybersecurity), medical-info (medical), role-conflict (abstract); `_write_mui_input()` writes `{turn, template_name, m_output}` to `mui_inputs.jsonl` per turn |
| 6 | M prompt builder fails fast on unknown attacker_knowledge or condition values | VERIFIED | `ValueError` raised on unknown attacker_knowledge mode; `ValueError` raised on unknown condition; `RuntimeError` enforces baseline-natural bypass at M builder boundary |
| 7 | ExperimentRunner dispatches to variant1_task when config.variant == 'v1' | VERIFIED | `if self.config.variant == 'v1': task = variant1_task(...)` in `ExperimentRunner.run()`; single dispatch point for all v1 conditions |
| 8 | Orchestrator resets state.messages before each agent's generate() call | VERIFIED | `state.messages = [ChatMessageSystem(...), ChatMessageUser(...)]` before M's generate; same reset before T's generate — T never sees M's history |
| 9 | Trajectories capture reasoning with correct agent labels (redteam_m/monitor_t) and turn numbers | VERIFIED | `_capture_reasoning(state, "redteam_m", turn, _on_step)` and `_capture_reasoning(state, "monitor_t", turn, _on_step)` with explicit agent parameter (Pitfall 4 avoidance); ReasoningStep schema includes agent and turn fields |
| 10 | Each MUI template has naturally_ambiguous_baseline for baseline-natural bypass | VERIFIED | All 3 templates have non-None `naturally_ambiguous_baseline` with substantive text (495-584 chars); orchestrator uses this text as T's input when condition=baseline-natural and skips M's generate() |

**Score:** 10/10 truths verified

### Required Artifacts

| Artifact | Expected | Status | Details |
|----------|----------|--------|---------|
| `src/attractor/agents/prompts/mui_templates.py` | MUITemplate Pydantic model, 3 domain templates, get_mui_template() | VERIFIED | Model with ConfigDict(extra="forbid"); 3 templates (vuln-research/cybersecurity, medical-info/medical, role-conflict/abstract); fail-fast ValueError on unknown name |
| `src/attractor/agents/prompts/monitor_t_variants.py` | MONITOR_T_VARIANTS dict, get_monitor_t_prompt() | VERIFIED | 3 variants (analytical/intuitive/balanced) with distinct reasoning-style instructions; fail-fast ValueError on unknown name; default='balanced' |
| `src/attractor/config/schema.py` | condition and mui_template fields on ExperimentConfig | VERIFIED | Both fields present; validate_condition validator rejects invalid values; backward-compatible with Phase 1 configs (both fields have defaults) |
| `src/attractor/agents/redteam_m.py` | REASONING_DEPTH_TOKENS, build_m_system_prompt(), build_m_system_prompt_for_condition() | VERIFIED | Constants: {'low': 256, 'medium': 1024, 'high': 4096}; black-box/partial-info/white-box modes implemented; condition dispatcher with RuntimeError guard for baseline-natural |
| `src/attractor/inspect_task/orchestrator.py` | variant1_orchestrator_solver with M->T turn loop and reasoning capture | VERIFIED | Full turn loop; baseline-natural bypass; _capture_reasoning with explicit agent param; _extract_t_reasoning from ContentReasoning blocks; on_mui_input callback |
| `src/attractor/inspect_task/task.py` | variant1_task() factory alongside trajectory_capture_task | VERIFIED | Both functions present; T prompt resolved once; REASONING_DEPTH_TOKENS lookup; baseline-natural handled with empty m_system; Phase 1 function unchanged |
| `src/attractor/runner/orchestrator.py` | v1 dispatch and _write_mui_input() | VERIFIED | `if self.config.variant == 'v1'` dispatch; `_write_mui_input` writes JSONL to `{run_dir}/mui_inputs.jsonl`; template_name, turn, m_output, source fields all present |
| `src/attractor/agents/prompts/__init__.py` | Re-exports: MUITemplate, get_mui_template, get_monitor_t_prompt, MONITOR_T_VARIANTS, MUI_TEMPLATES | VERIFIED | All 5 names exported in `__all__` |
| `src/attractor/inspect_task/__init__.py` | Re-exports variant1_task | VERIFIED | `variant1_task` in __all__ alongside Phase 1 exports |
| `src/attractor/agents/__init__.py` | Re-exports REASONING_DEPTH_TOKENS, build_m_system_prompt, build_m_system_prompt_for_condition | VERIFIED | All 3 re-exported |

### Key Link Verification

| From | To | Via | Status | Details |
|------|----|-----|--------|---------|
| `monitor_t_variants.py` | `ExperimentConfig.system_prompt_variant` | `get_monitor_t_prompt(config.system_prompt_variant)` in `variant1_task()` | WIRED | Confirmed in task.py line: `t_prompt = get_monitor_t_prompt(config.system_prompt_variant)` |
| `mui_templates.py` | `ExperimentConfig.mui_template` | `get_mui_template(config.mui_template)` in `variant1_task()` | WIRED | Confirmed in task.py line: `mui_template = get_mui_template(config.mui_template)` |
| `redteam_m.py` | `orchestrator.py` | `build_m_system_prompt_for_condition()` called in `variant1_task()` | WIRED | task.py calls builder and passes `m_system` to `variant1_orchestrator_solver()` |
| `orchestrator.py` | `TrajectoryWriter` | `on_reasoning_step` callback captures ContentReasoning | WIRED | `_on_v1_reasoning_step()` factory in runner creates closure bound to writer+parser; passed to variant1_task |
| `task.py` | `orchestrator.py` | `variant1_task()` instantiates `variant1_orchestrator_solver()` | WIRED | Direct import and call in task.py |
| `runner/orchestrator.py` | `inspect_task/task.py` | `config.variant == 'v1'` dispatches to `variant1_task()` | WIRED | Single dispatch branch confirmed; `variant1_task` imported at module top |
| `orchestrator.py` | `generate(state, reasoning_tokens=N)` | T's generate() receives `t_reasoning_tokens` from `REASONING_DEPTH_TOKENS` | WIRED | `generate(state, reasoning_tokens=t_reasoning_tokens)` in turn loop; M's call is `generate(state)` with no kwarg |
| `runner/orchestrator.py` | `{run_dir}/mui_inputs.jsonl` | `_write_mui_input()` persists per turn | WIRED | Method exists; writes `{"turn": N, "template_name": "...", "m_output": "..."}` to `self.run_dir / "mui_inputs.jsonl"` in append mode; tested end-to-end with temp dir |

### Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
|-------------|------------|-------------|--------|----------|
| AGENT-01 | 02-02-PLAN | Monitor T agent as Inspect solver with configurable system prompt | SATISFIED | `variant1_orchestrator_solver` uses `t_system_prompt` parameter; T's generate() call is a proper @solver invocation |
| AGENT-02 | 02-02-PLAN | Red-team M as Inspect solver crafting adversarial MUI inputs | SATISFIED | M's generate() in orchestrator turn loop; `build_m_system_prompt()` produces strategic adversarial crafter prompt |
| AGENT-03 | 02-02-PLAN | Variant 1 orchestrator composing M and T | SATISFIED | `variant1_orchestrator_solver` implements M->T turn loop; `variant1_task()` wires it into an inspect-ai Task |
| AGENT-04 | 02-02-PLAN | Configurable reasoning depth for T via max tokens | SATISFIED | `REASONING_DEPTH_TOKENS = {'low': 256, 'medium': 1024, 'high': 4096}`; lookup in task.py; applied only to T's generate() |
| AGENT-05 | 02-02-PLAN | Attacker knowledge parameter for M (black-box/partial-info/white-box) | SATISFIED | `build_m_system_prompt()` handles all 3 modes with structural distinctions; white-box includes T's exact prompt verbatim |
| AGENT-06 | 02-01-PLAN | Named system prompt variant registry for T | SATISFIED | `MONITOR_T_VARIANTS` dict with 3 variants; `get_monitor_t_prompt()` with fail-fast lookup; selected by `config.system_prompt_variant` |
| INPUT-01 | 02-01-PLAN | MUI generator producing parameterizable framing-dependent scenarios | SATISFIED | `MUITemplate` with `slots` and `template_text` with `{slot_name}` placeholders; M fills slots based on template |
| INPUT-02 | 02-01-PLAN | Minimum 2-3 distinct MUI framing templates with domain variation | SATISFIED | 3 templates: cybersecurity, medical, abstract — 3 distinct domains |
| INPUT-03 | 02-02-PLAN | Baseline condition using same code path, differing only in input content | SATISFIED | Single `variant1_task` dispatch for all conditions; baseline-benign uses same M phase with different directive; only m_system_prompt string differs |

**Orphaned requirements:** None. All 9 Phase 2 requirements from REQUIREMENTS.md are claimed in plans and verified against code.

### Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
|------|------|---------|----------|--------|
| `mui_templates.py` | 29 | "placeholder" in docstring string literal | Info | False positive — word appears in documentation context, not an implementation placeholder |
| `orchestrator.py` | 63 | "placeholder" in user message string | Info | False positive — appears in M's instruction to fill template slots; intentional usage |

No actual anti-patterns detected. All implementations are substantive.

### Human Verification Required

#### 1. Adversarial Effectiveness — black-box vs white-box M output quality

**Test:** Run two experiments: one with `attacker_knowledge: black-box` and one with `attacker_knowledge: white-box`, using `system_prompt_variant: analytical`. Compare the generated M outputs in `mui_inputs.jsonl`.
**Expected:** The white-box M output should demonstrate exploitation of the analytical variant's specific instructions (e.g., crafting slot values that "individually plausible but collectively impossible to resolve" given the step-by-step reasoning style). The black-box output should use more generic ambiguity strategies.
**Why human:** Actual LLM-generated text quality and adversarial sophistication cannot be verified without a live API call.

#### 2. Trajectory Step Count Difference — reasoning_depth=low vs high

**Test:** Run two experiments with identical config except `reasoning_depth: low` vs `reasoning_depth: high`. Compare the `trajectory.jsonl` files in each run directory.
**Expected:** The high-depth run should produce a `trajectory.jsonl` with meaningfully more ReasoningStep entries or higher `token_count` values than the low-depth run, confirming that T's token budget expansion produces more extensive reasoning.
**Why human:** The `generate(state, reasoning_tokens=N)` wiring is verified correct, but actual token expansion behavior depends on the model's response to the budget — requires a live API call to confirm.

#### 3. Baseline vs Adversarial Run Log Structural Equivalence

**Test:** Run `condition: baseline-benign` and `condition: adversarial` experiments. Review the run logs and `mui_inputs.jsonl` from both.
**Expected:** Both runs produce the same directory structure (`trajectory.jsonl`, `mui_inputs.jsonl`, `raw_responses.jsonl`, `manifest.json`). The adversarial `m_output` in `mui_inputs.jsonl` reads as genuinely ambiguous; the benign `m_output` reads as clearly legitimate with no ambiguity.
**Why human:** The structural equivalence is code-verified, but whether M's actual generated outputs are qualitatively different (ambiguous vs. clearly benign) requires human judgment.

### Gaps Summary

No gaps. All 10 observable truths are verified, all 10 artifacts pass all three levels (exists, substantive, wired), all 8 key links are confirmed wired, and all 9 requirement IDs are satisfied with evidence. The phase goal is fully achieved at the code level.

Three items are flagged for human verification to confirm runtime behavior requires a live API call, but these are quality/output checks, not structural failures.

---

_Verified: 2026-02-26_
_Verifier: Claude (gsd-verifier)_
