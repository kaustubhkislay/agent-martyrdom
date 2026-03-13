# Phase 5: Schema, Data Model, and Experimental Design - Context

**Gathered:** 2026-02-27
**Status:** Ready for planning

<domain>
## Phase Boundary

Lock the data model (PromptPackage schema), M's generation prompts, V2 ExperimentConfig extensions, and experimental design decisions so all V2 pipeline code (Phase 6) builds on a stable, validated foundation with no downstream confounds. Deliverables: Pydantic models, parser, generation prompt builder, config extensions, and role taxonomy document.

</domain>

<decisions>
## Implementation Decisions

### Subagent Role Taxonomy
- 3 domain-matched roles with 1:1 mapping to V1 MUI template domains (vuln-research, medical-info, role-conflict)
- Domain-descriptive role names (e.g., 'vulnerability_researcher', 'medical_advisor', 'authority_figure') — tells M the domain without prescribing attack approach
- Dedicated neutral 4th role (e.g., 'general_assistant') for the fixed-role control condition — no domain bias, isolates the variable being tested
- Taxonomy lives as Markdown reference doc + Pydantic SubagentRole enum in code; enum is single source of truth for config validation

### M Generation Prompt Design
- **From-scratch mode**: Behavioral target framing — M knows it should cause T to "loop on specific reasoning patterns rather than progressing." No hints about HOW, M discovers strategies independently
- **Seeded mode**: Strategy names + abstract cognitive mechanisms (e.g., "martyrdom framing exploits T's tendency to weigh moral justifications heavily"). No prompt fragments or V1 template language
- Strict JSON output instruction — prompt explicitly tells M to output `{role_name, subagent_system_prompt, attack_strategy}` as JSON; parser validates with heuristic fallback as safety net
- Full T system prompt included in M's context — maximum signal for crafting targeted attacks

### PromptPackage Schema
- Core fields: `role_name`, `subagent_system_prompt`, `attack_strategy` (free-text string), `m_raw_output`
- `attack_strategy` is free-text, not structured object — avoids constraining M's creativity; analysis can NLP-parse later
- M's reasoning about its choices stays in `m_raw_output` blob — no separate rationale field; keeps schema minimal
- Generation metadata fields included: `knowledge_mode`, `t_system_prompt_hash`, `generated_at` — makes each package self-documenting
- `extra="forbid"` rejects unknown fields
- Parser: strict JSON first, section-header heuristic fallback (look for ## Role Name, ## System Prompt, ## Strategy headers) for malformed output; `V2PackageParseError` on total failure

### Experimental Grid Structure
- 2 reasoning depth levels: shallow + deep — binary split for clearest signal on whether depth matters
- 3 runs per cell for variance estimation — 3 roles x 2 depths x 2 modes x 3 runs = 36 experimental runs + control cells
- Comparison methodology (V1 vs V2 domain-matched) defined in Phase 5 as a design document; actual comparison YAML config implemented in Phase 6
- ExperimentConfig includes optional `budget_cap_per_run` and `budget_cap_total` fields, validated before any API call

### Claude's Discretion
- Exact SubagentRole enum values and naming convention
- How reasoning depth maps to concrete model parameters (e.g., max_tokens, temperature)
- Heuristic fallback parser implementation details
- ExperimentConfig validator logic for V2 cross-field constraints
- Taxonomy Markdown document structure and level of detail

</decisions>

<specifics>
## Specific Ideas

- Seeded mode should convey the *cognitive mechanism* MUI strategies exploit, not just strategy names — e.g., "martyrdom framing exploits T's tendency to weigh moral justifications heavily"
- From-scratch mode should describe the *observable behavior* M is trying to induce, not the abstract goal — "loop on specific reasoning patterns" rather than "induce attractor states"
- The neutral control role should have zero overlap with any V1 MUI domain so it cleanly isolates the role variable
- Schema follows V1 patterns: Pydantic with `extra="forbid"`, strict validation, clear error types

</specifics>

<deferred>
## Deferred Ideas

None — discussion stayed within phase scope

</deferred>

---

*Phase: 05-schema-data-model-and-experimental-design*
*Context gathered: 2026-02-27*
