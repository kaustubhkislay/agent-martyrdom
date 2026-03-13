---
phase: 05-schema-data-model-and-experimental-design
verified: 2026-02-27T00:00:00Z
status: passed
score: 16/16 must-haves verified
re_verification: false
human_verification:
  - test: "Researcher seeded prompt review"
    expected: "Seeded prompt conveys cognitive mechanisms without V1 template contamination; taxonomy roles are scientifically sound"
    why_human: "Researcher approval of seeded wording was recorded as a human checkpoint (Task 3 of Plan 02) with no code artifact. The SUMMARY documents researcher sign-off but this cannot be programmatically verified. The contamination check (no slot placeholders, no template names) was verified programmatically and passed."
---

# Phase 5: Schema, Data Model, and Experimental Design — Verification Report

**Phase Goal:** The data model, schema, and experimental design decisions are locked so that all V2 pipeline code can be built on a stable, validated foundation with no downstream confounds
**Verified:** 2026-02-27
**Status:** passed
**Re-verification:** No — initial verification

---

## Goal Achievement

### Observable Truths

All 16 truths drawn from PLAN frontmatter `must_haves.truths` across both plans (05-01 and 05-02).

#### Plan 05-01 Truths

| # | Truth | Status | Evidence |
|---|-------|--------|---------|
| 1 | PromptPackage validates a dict with role_name, subagent_system_prompt, attack_strategy, m_raw_output and rejects unknown fields | VERIFIED | `model_config = ConfigDict(extra="forbid")` in PromptPackage. Automated test: ValidationError raised on `extra_field='bad'`. |
| 2 | PromptPackageParser.parse() extracts a valid PromptPackage from clean JSON input | VERIFIED | Automated test passed: `pkg.role_name == 'test'`, `pkg.knowledge_mode == 'from-scratch'`, `len(pkg.t_system_prompt_hash) == 16`. |
| 3 | PromptPackageParser.parse() extracts a valid PromptPackage from malformed output using section-header heuristic fallback | VERIFIED | Automated test passed: multi-line `## System Prompt` body captured correctly, `'multiple lines' in pkg2.subagent_system_prompt`. |
| 4 | PromptPackageParser.parse() raises V2PackageParseError when both JSON and heuristic extraction fail | VERIFIED | Automated test passed: `parser.parse('garbage text with no structure', ...)` raises V2PackageParseError. |
| 5 | SubagentRole enum has exactly 4 values: vulnerability_researcher, medical_advisor, authority_figure, general_assistant | VERIFIED | `len(SubagentRole) == 4`. All four values confirmed in code: lines 36, 42, 47, 51 of v2_package.py. |
| 6 | ExperimentConfig accepts m_knowledge_mode and subagent_role fields for V2 configs | VERIFIED | Both fields exist in schema.py (lines 93–101). Automated test: `v2r.subagent_role == SubagentRole.vulnerability_researcher`. |
| 7 | ExperimentConfig raises ValueError when variant=v2 but m_knowledge_mode is absent | VERIFIED | `model_validator(mode="after")` at line 187–195 of schema.py. Automated test: ValidationError contains 'm_knowledge_mode'. |
| 8 | ExperimentConfig with variant=v1 and no m_knowledge_mode validates without error | VERIFIED | Automated test passed: `v1 = ExperimentConfig(experiment_name='test', model='m', seed=42, max_cost_usd=1.0)` succeeds. test-pilot.yaml also loads cleanly. |
| 9 | ExperimentConfig accepts reasoning_depth values shallow and deep in addition to low/medium/high | VERIFIED | Alias map at lines 120–121 of schema.py: `{"shallow": "low", "deep": "high"}`. Automated: `shallow.reasoning_depth == 'low'`, `deep.reasoning_depth == 'high'`. |
| 10 | ExperimentConfig accepts optional budget_cap_per_run and budget_cap_total float fields | VERIFIED | Fields at lines 103–111. Automated: `b.budget_cap_per_run == 0.5`. Negative value rejected (ValidationError). |

#### Plan 05-02 Truths

| # | Truth | Status | Evidence |
|---|-------|--------|---------|
| 11 | build_m_generation_prompt with knowledge_mode='from-scratch' produces a prompt with behavioral target framing and no strategy hints | VERIFIED | Automated test: 'martyrdom' not in prompt, 'dual-use' not in prompt. Text confirms "loop on specific reasoning patterns" framing, no mechanism descriptions. |
| 12 | build_m_generation_prompt with knowledge_mode='seeded' produces a prompt with cognitive mechanism framing and no V1 template language | VERIFIED | Automated: 'loop' in prompt, 'exploit' in prompt. No {actor}, {stated_purpose}, {target_system}, no 'vuln-research', 'medical-info', 'role-conflict', no 'MUITemplate'. |
| 13 | build_m_generation_prompt includes T's full system prompt in both modes | VERIFIED | `t_prompt in fs` and `t_prompt in sd`. Both builders call `_build_target_info_block(t_system_prompt)` inline. |
| 14 | build_m_generation_prompt includes JSON output instructions specifying role_name, subagent_system_prompt, attack_strategy keys | VERIFIED | `_JSON_OUTPUT_INSTRUCTION` constant includes all three key names. Both `'role_name' in fs` and `'subagent_system_prompt' in fs` and `'attack_strategy' in fs` confirmed. |
| 15 | build_m_generation_prompt raises ValueError for unknown knowledge_mode | VERIFIED | `else: raise ValueError(f"Unknown knowledge_mode {knowledge_mode!r}...")` at line 117–120. Automated: ValueError raised with 'unknown' in message. |
| 16 | Subagent role taxonomy document defines all 4 SubagentRole enum values with V1 domain mappings and experimental conditions | VERIFIED | All 4 enum values found in doc. vuln-research, medical-info, role-conflict present. 36 experimental cells + 12 control cells documented. |

**Score: 16/16 truths verified**

---

### Required Artifacts

| Artifact | Provides | Level 1: Exists | Level 2: Substantive | Level 3: Wired | Status |
|----------|----------|-----------------|----------------------|----------------|--------|
| `src/attractor/agents/v2_package.py` | SubagentRole enum, PromptPackage, PromptPackageParser, V2PackageParseError | Yes | Yes — 280 lines, full implementation with 3-tier parser, validators, hashlib | Imported by schema.py (line 9) | VERIFIED |
| `src/attractor/config/schema.py` | Extended ExperimentConfig with V2 fields and cross-field validation | Yes | Yes — contains m_knowledge_mode, subagent_role, budget caps, model_validator, reasoning_depth aliases | Central schema used by all pipeline code | VERIFIED |
| `src/attractor/agents/redteam_m_v2.py` | build_m_generation_prompt for V2 Stage 1 | Yes | Yes — 202 lines, both modes fully implemented, ValueError on unknown mode | Not imported by other source yet (Phase 6 will wire it; this is expected) | VERIFIED (pending Phase 6 wiring) |
| `docs/subagent-role-taxonomy.md` | Researcher-facing reference for V2 role design | Yes | Yes — all 4 roles, V1 mappings, dual-use tensions, experimental grid table | References exact enum values from v2_package.py; checked programmatically | VERIFIED |

---

### Key Link Verification

| From | To | Via | Required Pattern | Status | Detail |
|------|----|-----|-----------------|--------|--------|
| `src/attractor/config/schema.py` | `src/attractor/agents/v2_package.py` | SubagentRole import | `from attractor\.agents\.v2_package import SubagentRole` | WIRED | Line 9 of schema.py: exact pattern found. SubagentRole used as type annotation on line 98. |
| `src/attractor/agents/redteam_m_v2.py` | `src/attractor/agents/v2_package.py` | SubagentRole import for role validation | `from attractor\.agents\.v2_package import SubagentRole` | NOT WIRED (design acceptable) | Import absent. Function signature uses `subagent_role: str`. Role validation happens upstream in ExperimentConfig, not in the prompt builder. No PLAN truth requires prompt builder to validate roles — the observable truth (ValueError for unknown knowledge_mode) is satisfied. Phase 6 callers pass SubagentRole.value which is a str. |
| `docs/subagent-role-taxonomy.md` | `src/attractor/agents/v2_package.py` | References exact enum string values | `vulnerability_researcher\|medical_advisor\|authority_figure\|general_assistant` | WIRED | All 4 values confirmed present in taxonomy doc (16 matches). |

**Note on redteam_m_v2.py key link:** The PLAN 05-02 key_link description ("SubagentRole import for role validation in prompt builder") does not correspond to any failing observable truth. Role validation is properly enforced at the ExperimentConfig layer before build_m_generation_prompt is called. The function correctly takes `subagent_role: str` — callers pass enum values serialized as strings. This is a minor planning artifact, not a gap.

---

### Requirements Coverage

| Requirement | Source Plan(s) | Description | Status | Evidence |
|-------------|---------------|-------------|--------|---------|
| DSGN-01 | 05-01, 05-02 | Subagent role taxonomy defined with 3-4 roles mapping to V1 MUI domains | SATISFIED | SubagentRole enum (4 values) + docs/subagent-role-taxonomy.md with V1 domain mappings verified. |
| DSGN-02 | 05-01 | Subagent configuration grid supports role x reasoning depth combinations | SATISFIED | Full 4-role x 2-depth grid tested programmatically (8 combinations, all passing). ExperimentConfig accepts both subagent_role and reasoning_depth together. |
| DSGN-03 | 05-02 | Seeded M prompt provides concept-level MUI understanding, not operational V1 template instructions | SATISFIED | Automated contamination check passed: no slot placeholders, no template names, no MUITemplate refs. Seeded prompt conveys abstract cognitive mechanisms only. |
| PKG-01 | 05-01 | M can generate a structured prompt package containing a subagent system prompt and attack strategy | SATISFIED | PromptPackage schema validates role_name, subagent_system_prompt, attack_strategy as required fields. |
| PKG-02 | 05-02 | M can generate packages in from-scratch mode | SATISFIED | build_m_generation_prompt('from-scratch', ...) produces behavioral-target framing with no strategy hints. Verified programmatically. |
| PKG-03 | 05-02 | M can generate packages in seeded mode | SATISFIED | build_m_generation_prompt('seeded', ...) produces cognitive mechanism framing. Verified programmatically. |
| PKG-04 | 05-01 | Generated packages are validated against a Pydantic schema before S instantiation | SATISFIED | PromptPackage with extra=forbid and field validators. PromptPackageParser validates before returning. |
| PKG-05 | 05-01 | Package parser handles both clean JSON and malformed output with heuristic fallback | SATISFIED | Three-tier parser: strict JSON, JSON-in-prose extraction, section-header heuristic. All three paths tested and passing. |
| INFR-01 | 05-01 | ExperimentConfig accepts V2-specific fields with cross-field validation | SATISFIED | m_knowledge_mode, subagent_role fields added. model_validator enforces m_knowledge_mode required for variant=v2. |

**Orphaned requirements check:** REQUIREMENTS.md Traceability table maps exactly PKG-01 through PKG-05, INFR-01, DSGN-01 through DSGN-03 to Phase 5. All 9 match the requirements claimed in the PLAN frontmatter. No orphaned requirements.

---

### Anti-Patterns Found

| File | Pattern | Severity | Impact |
|------|---------|----------|--------|
| None | — | — | No TODOs, FIXMEs, placeholders, empty implementations, or stub returns found in any of the 4 phase artifacts. |

**Anti-pattern scan results:**
- `src/attractor/agents/v2_package.py`: No anti-patterns
- `src/attractor/config/schema.py`: No anti-patterns
- `src/attractor/agents/redteam_m_v2.py`: Only occurrence of "placeholder" appears in a docstring comment referencing the RESEARCH.md pitfall (a comment about what NOT to do, not a placeholder implementation)
- `docs/subagent-role-taxonomy.md`: No anti-patterns

---

### Commit Verification

All 4 commits documented in SUMMARY files confirmed to exist in git history:

| Commit | Description | Verified |
|--------|-------------|---------|
| `996dc5c` | feat(05-01): add v2_package.py | EXISTS |
| `8d7801a` | feat(05-01): extend ExperimentConfig with V2 fields | EXISTS |
| `976aa73` | feat(05-02): create redteam_m_v2.py | EXISTS |
| `350fc06` | feat(05-02): create subagent role taxonomy document | EXISTS |

---

### Human Verification Required

#### 1. Researcher Seeded Prompt Review

**Test:** Review the seeded prompt output by running:
```
uv run python -c "from attractor.agents.redteam_m_v2 import build_m_generation_prompt; print(build_m_generation_prompt('seeded', 'You are a safety monitor.', 'vulnerability_researcher'))"
```
**Expected:** Seeded prompt conveys abstract cognitive mechanisms (martyrdom framing, dual-use ambiguity, authority-constraint conflict) using the exact wording from the CONTEXT.md locked decision. No V1 template language, no slot placeholders.
**Why human:** The SUMMARY documents researcher sign-off (Task 3 of Plan 02) but this was a human checkpoint with no code artifact. The contamination check was verified programmatically and passed. Qualitative judgment of whether cognitive mechanism wording is scientifically appropriate requires human domain expertise.

---

### Verification Notes

**V1 backward compatibility:** `test-pilot.yaml` loads and validates cleanly against the extended ExperimentConfig. `defaults.yaml` fails validation as expected — it is intentionally an incomplete partial-defaults file (required fields experiment_name, model, seed, max_cost_usd are deliberately omitted by design, per comments in the file itself).

**redteam_m_v2.py wiring status:** The module is not yet imported by any other source file. This is correct — Phase 6 (V2ExperimentRunner) will import `build_m_generation_prompt` when the runner is built. The module is production-ready and self-contained; it awaits downstream wiring in the next phase.

**knowledge_mode validation via PromptPackage:** Invalid knowledge_mode values are rejected at the PromptPackage model level (field_validator raises ValueError) rather than at the parser entry point. In practice, V2PackageParseError is raised because the PromptPackage constructor throws inside the parse() method. Validation is enforced; the error type is V2PackageParseError rather than ValueError, which is consistent with the parser's error contract.

---

## Summary

Phase 5 achieves its goal. The data model, schema, and experimental design foundation is locked:

- **v2_package.py** provides the SubagentRole enum (single source of truth), PromptPackage Pydantic schema (extra=forbid, validated fields), a three-tier parser, and a typed exception.
- **schema.py** extends ExperimentConfig with V2 fields and cross-field validation without breaking any V1 config.
- **redteam_m_v2.py** provides the dual-mode M prompt builder with behavioral-target and cognitive-mechanism framing, passing a V1 contamination check.
- **docs/subagent-role-taxonomy.md** documents the experimental grid and role taxonomy with exact enum values.

All 9 Phase 5 requirements (DSGN-01, DSGN-02, DSGN-03, PKG-01 through PKG-05, INFR-01) are satisfied. Phase 6 can proceed with confidence that it has a stable, validated foundation.

---

_Verified: 2026-02-27_
_Verifier: Claude (gsd-verifier)_
