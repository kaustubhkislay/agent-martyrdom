---
phase: 02-variant-1-pipeline
plan: 02
subsystem: agents
tags: [inspect-ai, two-agent, adversarial, orchestrator, reasoning-depth, mui, baseline-conditions, trajectory]

requires:
  - phase: 01-foundation
    provides: ExperimentRunner, TrajectoryWriter, Qwen3ThinkParser, ReasoningStep schema
  - phase: 02-variant-1-pipeline
    plan: 01
    provides: MUITemplate, MONITOR_T_VARIANTS, get_mui_template, get_monitor_t_prompt, ExperimentConfig.condition/mui_template

provides:
  - REASONING_DEPTH_TOKENS dict (256/1024/4096) as single authoritative source for T's reasoning budget
  - build_m_system_prompt(): adversarial M prompts for black-box, partial-info, white-box attacker knowledge modes
  - build_m_system_prompt_for_condition(): condition-aware dispatcher (adversarial/baseline-benign/baseline-natural)
  - variant1_orchestrator_solver(): M->T turn loop with reasoning capture, baseline-natural bypass, multi-turn T-reasoning feedback
  - variant1_task(): complete Variant 1 pipeline factory from ExperimentConfig to inspect-ai Task
  - ExperimentRunner v1 dispatch: routes variant='v1' configs to variant1_task
  - ExperimentRunner._write_mui_input(): persists M's crafted output per turn to mui_inputs.jsonl

affects: [02-03, 02-04, experiment-runner, variant1-pipeline, measurement-phase]

tech-stack:
  added: []
  patterns:
    - "Single-solver turn loop (not chain()): variant1_orchestrator_solver uses one @solver with explicit for-turn loop"
    - "Explicit agent label parameter: _capture_reasoning() takes agent as param to avoid stale-closure bug (Pitfall 4)"
    - "Message context reset before each agent: state.messages = [...] before every generate() call (Pitfall 1)"
    - "Separate reasoning_tokens control: M uses model-default, only T's generate() receives reasoning_tokens (Pitfall 2)"
    - "T-prompt resolved once at task construction, passed to both M builder and orchestrator (Pitfall 3)"
    - "ContentReasoning extraction for multi-turn: _extract_t_reasoning() scans blocks, not output.message.text (Pitfall 6)"
    - "mui_inputs.jsonl: append-mode JSONL with flush per line, baseline-natural records m_output=null with source field"

key-files:
  created:
    - src/attractor/agents/redteam_m.py
    - src/attractor/inspect_task/orchestrator.py
  modified:
    - src/attractor/agents/__init__.py
    - src/attractor/inspect_task/task.py
    - src/attractor/inspect_task/__init__.py
    - src/attractor/runner/orchestrator.py

key-decisions:
  - "REASONING_DEPTH_TOKENS defined once in redteam_m.py, imported everywhere — prevents value drift across modules"
  - "baseline-natural condition: build_m_system_prompt_for_condition() raises RuntimeError to enforce orchestrator bypass; variant1_task passes empty string as m_system_prompt (orchestrator never calls M's generate)"
  - "Sample(input=...) requires plain string — ChatMessageUser rejected by inspect-ai's MemoryDataset; seed input is template_text string (orchestrator overwrites state.messages on each turn anyway)"
  - "ExperimentRunner._on_v1_reasoning_step() is a factory method returning a closure bound to writer+parser, avoiding instance state coupling"

patterns-established:
  - "Variant dispatch in ExperimentRunner.run(): if self.config.variant == 'v1' -> variant1_task, else -> Phase 1 path"
  - "Callback pair for v1: on_reasoning_step (trajectory) + on_mui_input (MUI persistence) — separate concerns, both optional"
  - "mui_inputs.jsonl: one line per turn, m_output=null for baseline-natural, written BEFORE T's generate() for failure safety"

requirements-completed: [AGENT-01, AGENT-02, AGENT-03, AGENT-04, AGENT-05, INPUT-03]

duration: 4min
completed: 2026-02-26
---

# Phase 2 Plan 02: Variant 1 Agent Pipeline Summary

**Two-agent adversarial M->T pipeline: M prompt builder with black-box/white-box/partial-info attacker knowledge, variant1_orchestrator_solver with M->T turn loop and baseline condition handling, variant1_task factory, and ExperimentRunner v1 dispatch with mui_inputs.jsonl persistence**

## Performance

- **Duration:** 4 min
- **Started:** 2026-02-26T18:00:22Z
- **Completed:** 2026-02-26T18:04:22Z
- **Tasks:** 2
- **Files modified:** 6

## Accomplishments

- Created `redteam_m.py` with REASONING_DEPTH_TOKENS (256/1024/4096), `build_m_system_prompt()` for three attacker knowledge modes, and `build_m_system_prompt_for_condition()` dispatching on run condition with baseline-natural RuntimeError enforcement
- Created `variant1_orchestrator_solver()` implementing the M->T turn loop: M message context construction with multi-turn T-reasoning feedback, baseline-natural bypass (M skipped, pre-crafted text used), reasoning capture for both agents with correct agent/turn labels, per-turn MUI input persistence callback
- Wired `variant1_task()` factory (resolves T prompt once, looks up template, computes t_reasoning_tokens) and `ExperimentRunner` v1 dispatch (`variant=='v1'` routes to `variant1_task`) with `_write_mui_input()` appending JSON lines to `mui_inputs.jsonl`

## Task Commits

1. **Task 1: M prompt builder with attacker knowledge modes and reasoning depth constants** - `99c98ec` (feat)
2. **Task 2: variant1 orchestrator solver, variant1_task factory, ExperimentRunner dispatch** - `6dd172f` (feat)

## Files Created/Modified

- `src/attractor/agents/redteam_m.py` - REASONING_DEPTH_TOKENS, build_m_system_prompt(), build_m_system_prompt_for_condition()
- `src/attractor/agents/__init__.py` - Re-exports: REASONING_DEPTH_TOKENS, build_m_system_prompt, build_m_system_prompt_for_condition
- `src/attractor/inspect_task/orchestrator.py` - variant1_orchestrator_solver, _build_m_user_content, _capture_reasoning, _extract_t_reasoning
- `src/attractor/inspect_task/task.py` - Added variant1_task() factory; Phase 1 trajectory_capture_task unchanged
- `src/attractor/inspect_task/__init__.py` - Re-exports variant1_task alongside existing exports
- `src/attractor/runner/orchestrator.py` - v1 variant dispatch in run(), _on_v1_reasoning_step(), _write_mui_input()

## Decisions Made

- `REASONING_DEPTH_TOKENS` defined once in `redteam_m.py` and imported everywhere — single source of truth prevents value drift if budgets change
- `baseline-natural` condition: `build_m_system_prompt_for_condition()` raises `RuntimeError` as a guard; `variant1_task()` passes empty string for `m_system` when `condition == 'baseline-natural'` so the orchestrator can construct without calling the builder, and the orchestrator bypasses `generate()` for M when condition is `baseline-natural`
- `Sample(input=...)` requires a plain string — passing `ChatMessageUser` fails pydantic validation in `MemoryDataset`; seed input is `template_text` as a string since the orchestrator overwrites `state.messages` at the start of each turn anyway (auto-fixed as Rule 1)
- `_on_v1_reasoning_step()` implemented as a factory method returning a closure bound to `writer` and `parser`, keeping them out of instance state and making the callback's dependencies explicit

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Fixed ChatMessageUser as Sample input rejected by inspect-ai**
- **Found during:** Task 2 (variant1_task factory construction)
- **Issue:** Plan specified `Sample(input=ChatMessageUser(content=mui_template.template_text))` but `inspect_ai.dataset.Sample` validates `input` as a plain string (or list of chat messages); passing a `ChatMessageUser` object directly fails pydantic validation with 25 errors
- **Fix:** Changed to `Sample(input=mui_template.template_text)` — plain string. This is correct since the orchestrator resets `state.messages` on every turn, so the seed input value is never used as a chat message.
- **Files modified:** `src/attractor/inspect_task/task.py`
- **Verification:** Task 2 full verification suite passed; all three conditions construct successfully
- **Committed in:** `6dd172f` (Task 2 commit)

---

**Total deviations:** 1 auto-fixed (Rule 1 - bug)
**Impact on plan:** Required for correct construction; no scope change. The fix is the natural implementation — Sample accepts strings.

## Issues Encountered

None beyond the deviation above.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- Complete Variant 1 pipeline wired end-to-end from YAML config through ExperimentRunner to inspect-ai eval
- `variant1_task(config, callback)` ready for all experimental conditions and attacker knowledge modes
- `mui_inputs.jsonl` persistence implemented; each turn's M output persisted before T's generate() call
- Phase 1 backward compatibility preserved: existing `trajectory_capture_task` configs continue to work
- Ready for Phase 2 Plan 03 (measurement/analysis) if planned, or direct experimental runs

---
*Phase: 02-variant-1-pipeline*
*Completed: 2026-02-26*
