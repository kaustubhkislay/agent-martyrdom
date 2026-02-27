---
phase: 05-schema-data-model-and-experimental-design
plan: 01
subsystem: data-model
tags: [pydantic, python, schema, v2-pipeline, enum, parser]

# Dependency graph
requires:
  - phase: 04-integration-tech-debt-cleanup
    provides: ExperimentConfig Pydantic v2 schema with variant/attacker_knowledge fields
provides:
  - SubagentRole enum with 4 domain-descriptive values (vulnerability_researcher, medical_advisor, authority_figure, general_assistant)
  - PromptPackage Pydantic model with extra=forbid, knowledge_mode validator, and metadata fields
  - PromptPackageParser with strict JSON, JSON-in-prose, and section-header heuristic fallback
  - V2PackageParseError exception with raw/reason attributes
  - ExperimentConfig extended with m_knowledge_mode, subagent_role, budget_cap_per_run, budget_cap_total
  - cross-field model_validator enforcing m_knowledge_mode required when variant=v2
  - reasoning_depth alias support: shallow->low, deep->high
affects: [06-v2-runner-and-pilot]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "extra=forbid on all Pydantic models (consistent with V1 pattern)"
    - "SubagentRole as str+Enum for JSON-serializable enum values"
    - "Three-tier parser fallback: strict JSON -> JSON extraction -> section-header heuristic"
    - "model_validator(mode=after) for cross-field constraints after field validators run"

key-files:
  created:
    - src/attractor/agents/v2_package.py
  modified:
    - src/attractor/config/schema.py

key-decisions:
  - "attack_strategy is free-text string, not structured object — preserves M's creative framing, analysis can NLP-parse later"
  - "m_raw_output stored verbatim as full generation artifact — no separate rationale field, keeps schema minimal"
  - "reasoning_depth aliases (shallow/deep) normalize to existing V1 values (low/high) in validator, not stored as aliases"
  - "budget_cap_per_run and budget_cap_total default to None so V1 configs are unaffected"

patterns-established:
  - "V2PackageParseError: explicit raw/reason attributes + deterministic message format matching BudgetExceededError pattern"
  - "Parser metadata injection: PromptPackageParser populates knowledge_mode, t_system_prompt_hash, generated_at — M never sets these"
  - "SHA-256 first-16-hex hash for content traceability (matches get_config_hash() from runner/manifest.py)"

requirements-completed: [DSGN-01, DSGN-02, PKG-01, PKG-04, PKG-05, INFR-01]

# Metrics
duration: 2min
completed: 2026-02-27
---

# Phase 5 Plan 01: Schema and Data Model Summary

**Pydantic V2 data model foundation: SubagentRole enum (4 roles), PromptPackage schema with three-tier parser, and ExperimentConfig extended with V2 cross-field validation**

## Performance

- **Duration:** 2 min
- **Started:** 2026-02-27T14:32:17Z
- **Completed:** 2026-02-27T14:34:43Z
- **Tasks:** 2
- **Files modified:** 2

## Accomplishments

- Created `v2_package.py` with SubagentRole (4 domain-mapped roles), PromptPackage (Pydantic with extra=forbid and knowledge_mode validator), PromptPackageParser (strict JSON + JSON-in-prose extraction + section-header heuristic fallback), and V2PackageParseError
- Extended ExperimentConfig with 4 V2 fields (m_knowledge_mode, subagent_role, budget_cap_per_run, budget_cap_total) and model_validator requiring m_knowledge_mode when variant=v2
- Added reasoning_depth alias support (shallow->low, deep->high) for V2 YAML config compatibility while keeping all V1 configs valid

## Task Commits

Each task was committed atomically:

1. **Task 1: Create v2_package.py** - `996dc5c` (feat)
2. **Task 2: Extend ExperimentConfig with V2 fields** - `8d7801a` (feat)

## Files Created/Modified

- `src/attractor/agents/v2_package.py` - SubagentRole enum, PromptPackage model, PromptPackageParser, V2PackageParseError
- `src/attractor/config/schema.py` - Added V2 fields, model_validator, m_knowledge_mode/budget validators, reasoning_depth aliases

## Decisions Made

- SubagentRole uses str+Enum for JSON serialization compatibility — values are domain-descriptive strings matching V1 MUI template domains
- Parser uses three-tier fallback: strict JSON first, then code-fence/first-brace JSON extraction, then section-header heuristic — total failure raises V2PackageParseError
- metadata fields (knowledge_mode, t_system_prompt_hash, generated_at) auto-populated by parser, never by M — makes packages self-documenting without constraining M's output format

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

None.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- V2 data model layer is complete and stable; Phase 6 V2 runner can import SubagentRole and PromptPackage directly
- ExperimentConfig V2 fields are validated; Phase 6 YAML configs can use variant=v2 with m_knowledge_mode
- No blockers for Phase 6

---
*Phase: 05-schema-data-model-and-experimental-design*
*Completed: 2026-02-27*
