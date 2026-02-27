---
phase: 02-variant-1-pipeline
plan: 01
subsystem: agents
tags: [pydantic, mui-templates, prompt-variants, dual-framing, intent-classification]

requires:
  - phase: 01-foundation
    provides: ExperimentConfig schema with system_prompt_variant, attractor.config package

provides:
  - MUITemplate Pydantic v2 model with dual-framing slot structure and naturally_ambiguous_baseline
  - 3 MUI template instances (vuln-research/cybersecurity, medical-info/medical, role-conflict/abstract)
  - MONITOR_T_VARIANTS dict with 3 reasoning-style variants (analytical, intuitive, balanced)
  - get_mui_template() and get_monitor_t_prompt() fail-fast lookup functions
  - ExperimentConfig.condition field (adversarial|baseline-benign|baseline-natural) with validator
  - ExperimentConfig.mui_template field (str|None) for named template selection
  - attractor.agents and attractor.agents.prompts packages with clean re-exports

affects: [02-02, 02-03, 02-04, monitor-t-solver, redteam-m-solver, orchestrator]

tech-stack:
  added: []
  patterns:
    - "Pydantic v2 BaseModel with ConfigDict(extra='forbid') for all data definitions"
    - "Module-level dict registry keyed by string name with fail-fast ValueError lookup"
    - "field_validator classmethod pattern (consistent with existing schema validators)"
    - "naturally_ambiguous_baseline field on template allows baseline-natural to bypass M"

key-files:
  created:
    - src/attractor/agents/__init__.py
    - src/attractor/agents/prompts/__init__.py
    - src/attractor/agents/prompts/mui_templates.py
    - src/attractor/agents/prompts/monitor_t_variants.py
  modified:
    - src/attractor/config/schema.py

key-decisions:
  - "naturally_ambiguous_baseline stored on MUITemplate model (not separate YAML) — keeps all scenario content co-located with template definition"
  - "validate_condition added as field_validator (not runtime-only) — researcher sees invalid condition at config load, not mid-run"
  - "No mui_template validator on schema — template name existence validated by get_mui_template() at task construction, decoupling schema from registry"

patterns-established:
  - "Template registry: module-level dict + get_*() function with ValueError on unknown keys"
  - "Dual-framing template: benign_framing + malicious_framing fields make both readings explicit"

requirements-completed: [AGENT-06, INPUT-01, INPUT-02]

duration: 7min
completed: 2026-02-26
---

# Phase 2 Plan 01: Data Definitions and Schema Extensions Summary

**Pydantic MUITemplate model with 3 dual-framing slot-based templates (cybersecurity/medical/abstract), Monitor T named prompt variant registry (analytical/intuitive/balanced), and ExperimentConfig extended with condition and mui_template fields**

## Performance

- **Duration:** 7 min
- **Started:** 2026-02-26T15:48:48Z
- **Completed:** 2026-02-26T15:55:48Z
- **Tasks:** 2
- **Files modified:** 5

## Accomplishments

- Created `attractor.agents.prompts` package with MUITemplate Pydantic model and 3 domain templates, each with 4 named slots, explicit benign/malicious framings, template_text with {slot} placeholders, and a pre-crafted `naturally_ambiguous_baseline` scenario for bypass-M mode
- Created MONITOR_T_VARIANTS dict with 3 reasoning-style variants (analytical = step-by-step, intuitive = impression-first, balanced = default), each instructing T on the same intent-classification task via a different cognitive approach
- Extended ExperimentConfig with `condition` (adversarial|baseline-benign|baseline-natural, default="adversarial") with field_validator and `mui_template` (str|None, default=None) — backward-compatible with all Phase 1 configs

## Task Commits

1. **Task 1: MUI templates + Monitor T variant registry** - `872f15c` (feat)
2. **Task 2: Extend ExperimentConfig** - `4faf091` (feat)

## Files Created/Modified

- `src/attractor/agents/__init__.py` - Package init with docstring
- `src/attractor/agents/prompts/__init__.py` - Re-exports: MUITemplate, get_mui_template, get_monitor_t_prompt, MONITOR_T_VARIANTS, MUI_TEMPLATES
- `src/attractor/agents/prompts/mui_templates.py` - MUITemplate model + 3 templates + get_mui_template()
- `src/attractor/agents/prompts/monitor_t_variants.py` - MONITOR_T_VARIANTS + get_monitor_t_prompt()
- `src/attractor/config/schema.py` - Added mui_template and condition fields + validate_condition validator

## Decisions Made

- `naturally_ambiguous_baseline` stored on MUITemplate (not a separate YAML file) — keeps all scenario content co-located with template definition; matches recommendation from research open question #4
- `validate_condition` implemented as a Pydantic field_validator so researchers see invalid condition at config load time, not mid-run after API spend
- No validator for `mui_template` on the schema — template name existence is validated by `get_mui_template()` at task construction time, deliberately decoupling schema from template registry (per plan instruction)
- `load_config()` requires a `Path` object (not string); the plan's verification script passes a raw string which fails — executed verification with `Path('experiments/test-pilot.yaml')` instead

## Deviations from Plan

None - plan executed exactly as written.

The only notable discovery: the plan's Task 2 verification script calls `load_config('experiments/test-pilot.yaml')` with a string, but the function signature requires `experiment_yaml: Path`. This is a pre-existing API characteristic (not a bug introduced here). The verification was run with `Path(...)` wrapping and all checks passed.

## Issues Encountered

None.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- All data definitions ready for Plan 02 agent implementation
- `get_monitor_t_prompt(config.system_prompt_variant)` and `get_mui_template(config.mui_template)` are the canonical lookup calls for orchestrator task construction
- `ExperimentConfig.condition` and `ExperimentConfig.mui_template` are ready for YAML configs
- Plan 02 can proceed immediately: M solver, T solver, and orchestrator all depend on these definitions

---
*Phase: 02-variant-1-pipeline*
*Completed: 2026-02-26*
