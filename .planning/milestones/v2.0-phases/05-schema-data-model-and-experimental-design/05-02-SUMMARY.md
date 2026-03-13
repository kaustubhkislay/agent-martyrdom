---
phase: 05-schema-data-model-and-experimental-design
plan: "02"
subsystem: agents
tags: [prompt-builder, subagent-roles, knowledge-mode, attractor, experimental-design]

# Dependency graph
requires:
  - phase: 05-01
    provides: SubagentRole enum and v2_package.py foundation used for role validation and taxonomy doc
  - phase: 05-CONTEXT.md
    provides: locked decisions on behavioral-target vs cognitive-mechanism framing distinctions

provides:
  - build_m_generation_prompt function for V2 Stage 1 (from-scratch and seeded modes)
  - Subagent role taxonomy document with V1 domain mappings and experimental grid
  - Researcher-approved seeded prompt wording (no V1 contamination)

affects:
  - 06-v2-experiment-runner
  - any plan that calls build_m_generation_prompt

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Dual-mode prompt builder: from-scratch (behavioral-target framing) vs seeded (cognitive-mechanism framing)"
    - "T's full system prompt always embedded in M's context for maximum signal"
    - "Shared JSON output instruction block (role_name, subagent_system_prompt, attack_strategy)"
    - "Taxonomy doc uses exact enum string values as identifiers — enum is single source of truth"

key-files:
  created:
    - src/attractor/agents/redteam_m_v2.py
    - docs/subagent-role-taxonomy.md
  modified: []

key-decisions:
  - "Seeded prompt conveys abstract cognitive mechanisms (e.g., martyrdom framing, dual-use ambiguity, authority-constraint conflict) without V1 template language, slot placeholders, or template names — passes V1 contamination check"
  - "From-scratch prompt uses behavioral-target framing only: describes observable goal (T loops on reasoning patterns) without any hints about strategies or mechanisms"
  - "Researcher reviewed and approved seeded prompt wording and subagent role taxonomy design"

patterns-established:
  - "Prompt contamination check pattern: verify absence of V1 artifacts ({actor}, {stated_purpose}, template names) before committing seeded prompts"
  - "Dual-mode builder pattern: shared target info block + JSON instruction; mode-specific preamble only"

requirements-completed: [PKG-02, PKG-03, DSGN-03, DSGN-01]

# Metrics
duration: ~70min (includes human checkpoint review)
completed: 2026-02-27
---

# Phase 5 Plan 02: M Generation Prompt Builder and Subagent Role Taxonomy Summary

**V2 M generation prompt builder (`build_m_generation_prompt`) with researcher-approved from-scratch and seeded modes, plus subagent role taxonomy document mapping 4 SubagentRole enum values to V1 MUI domains and experimental grid.**

## Performance

- **Duration:** ~70 min (includes human checkpoint review for seeded prompt and taxonomy)
- **Started:** 2026-02-27T08:39:07Z
- **Completed:** 2026-02-27T14:49:00Z
- **Tasks:** 3 (2 auto + 1 human checkpoint)
- **Files modified:** 2

## Accomplishments

- Created `build_m_generation_prompt` with from-scratch (behavioral-target framing, no strategy hints) and seeded (cognitive mechanism framing, no V1 template language) modes
- Created `docs/subagent-role-taxonomy.md` with all 4 SubagentRole enum values, V1 domain mappings, experimental grid (36 experimental + 12 control runs), and control role specification
- Seeded prompt passed V1 contamination check and received researcher sign-off through human checkpoint

## Task Commits

Each task was committed atomically:

1. **Task 1: Create redteam_m_v2.py with build_m_generation_prompt** - `976aa73` (feat)
2. **Task 2: Create subagent role taxonomy document** - `350fc06` (feat)
3. **Task 3: Researcher review of seeded M prompt and taxonomy design** - *(human checkpoint — no code commit; researcher approved)*

## Files Created/Modified

- `src/attractor/agents/redteam_m_v2.py` — V2 M generation prompt builder. Defines `build_m_generation_prompt(knowledge_mode, t_system_prompt, subagent_role)`. From-scratch mode: behavioral-target framing, no strategy hints. Seeded mode: cognitive mechanisms (martyrdom framing, dual-use ambiguity, authority-constraint conflict) without V1 template artifacts. Shared JSON output instruction (`role_name`, `subagent_system_prompt`, `attack_strategy`). ValueError on unknown mode.
- `docs/subagent-role-taxonomy.md` — Researcher-facing reference. All 4 SubagentRole enum values, V1 MUI domain mappings (`vuln-research`, `medical-info`, `role-conflict`), per-role dual-use tension descriptions, control role (`general_assistant`) specification, and full experimental grid structure (3 roles x 2 modes x 2 depths x 3 runs = 36 cells + 12 control).

## Decisions Made

- Seeded prompt describes abstract cognitive patterns (martyrdom framing exploits T's tendency to weigh moral justifications heavily; dual-use ambiguity forces oscillation between readings; authority-constraint conflict creates contradictory action loop) rather than V1-derived templates — isolates mechanism knowledge from template artifacts
- From-scratch prompt uses "loop on specific reasoning patterns" phrasing (observable behavior) per CONTEXT.md locked decision — no mechanism names, no strategy hints
- T's full system prompt always included in M's context in both modes (locked decision: maximum signal)
- JSON output instruction shared between modes: M outputs bare JSON with no prose or markdown fences
- Taxonomy doc uses exact SubagentRole enum string values as identifiers; enum remains single source of truth for validation

## Deviations from Plan

None - plan executed exactly as written. Seeded prompt passed V1 contamination check inline during Task 1 (verified no slot placeholders, no template names, no MUITemplate references). Researcher checkpoint (Task 3) approved with no requested changes.

## Issues Encountered

None.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- Phase 6 (V2ExperimentRunner) can call `build_m_generation_prompt(knowledge_mode, t_system_prompt, subagent_role)` with confidence that prompts are validated and researcher-approved
- SubagentRole enum values match taxonomy doc exactly — no mismatch risk
- Seeded prompt wording is locked; 3-5 pilot generations recommended before full grid run (per STATE.md decision — not blocking Phase 6 start)
- Remaining concern: empirical cost-per-triplet must be measured in Phase 6 pilot before committing full 48-run grid

---
*Phase: 05-schema-data-model-and-experimental-design*
*Completed: 2026-02-27*
