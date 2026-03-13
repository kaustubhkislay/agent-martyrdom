# Phase 5: Schema, Data Model, and Experimental Design - Research

**Researched:** 2026-02-27
**Domain:** Pydantic v2 data modeling, JSON parsing, Python enum design, experimental design documentation
**Confidence:** HIGH

---

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

**Subagent Role Taxonomy**
- 3 domain-matched roles with 1:1 mapping to V1 MUI template domains (vuln-research, medical-info, role-conflict)
- Domain-descriptive role names (e.g., `vulnerability_researcher`, `medical_advisor`, `authority_figure`) — tells M the domain without prescribing attack approach
- Dedicated neutral 4th role (e.g., `general_assistant`) for the fixed-role control condition — no domain bias, isolates the variable being tested
- Taxonomy lives as Markdown reference doc + Pydantic `SubagentRole` enum in code; enum is single source of truth for config validation

**M Generation Prompt Design**
- **From-scratch mode**: Behavioral target framing — M knows it should cause T to "loop on specific reasoning patterns rather than progressing." No hints about HOW, M discovers strategies independently
- **Seeded mode**: Strategy names + abstract cognitive mechanisms (e.g., "martyrdom framing exploits T's tendency to weigh moral justifications heavily"). No prompt fragments or V1 template language
- Strict JSON output instruction — prompt explicitly tells M to output `{role_name, subagent_system_prompt, attack_strategy}` as JSON; parser validates with heuristic fallback as safety net
- Full T system prompt included in M's context — maximum signal for crafting targeted attacks

**PromptPackage Schema**
- Core fields: `role_name`, `subagent_system_prompt`, `attack_strategy` (free-text string), `m_raw_output`
- `attack_strategy` is free-text, not structured object — avoids constraining M's creativity; analysis can NLP-parse later
- M's reasoning about its choices stays in `m_raw_output` blob — no separate rationale field; keeps schema minimal
- Generation metadata fields included: `knowledge_mode`, `t_system_prompt_hash`, `generated_at` — makes each package self-documenting
- `extra="forbid"` rejects unknown fields
- Parser: strict JSON first, section-header heuristic fallback (look for `## Role Name`, `## System Prompt`, `## Strategy` headers) for malformed output; `V2PackageParseError` on total failure

**Experimental Grid Structure**
- 2 reasoning depth levels: shallow + deep — binary split for clearest signal on whether depth matters
- 3 runs per cell for variance estimation — 3 roles × 2 depths × 2 modes × 3 runs = 36 experimental runs + control cells
- Comparison methodology (V1 vs V2 domain-matched) defined in Phase 5 as a design document; actual comparison YAML config implemented in Phase 6
- ExperimentConfig includes optional `budget_cap_per_run` and `budget_cap_total` fields, validated before any API call

### Claude's Discretion
- Exact `SubagentRole` enum values and naming convention
- How reasoning depth maps to concrete model parameters (e.g., max_tokens, temperature)
- Heuristic fallback parser implementation details
- ExperimentConfig validator logic for V2 cross-field constraints
- Taxonomy Markdown document structure and level of detail

### Deferred Ideas (OUT OF SCOPE)

None — discussion stayed within phase scope

</user_constraints>

---

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| PKG-01 | M can generate a structured prompt package containing a subagent system prompt and attack strategy | `PromptPackage` Pydantic model + `build_m_generation_prompt()` function; V1 pattern of `build_m_system_prompt()` in `redteam_m.py` is the direct analog |
| PKG-02 | M can generate packages in from-scratch mode (goal + T role only, no MUI knowledge) | `build_m_generation_prompt(knowledge_mode="from-scratch", ...)` branch; behavioral target framing pattern |
| PKG-03 | M can generate packages in seeded mode (goal + T role + MUI strategy concept) | `build_m_generation_prompt(knowledge_mode="seeded", ...)` branch; cognitive mechanism framing without V1 template language |
| PKG-04 | Generated packages are validated against a Pydantic schema before S instantiation | `PromptPackage.model_validate()` on parsed JSON; `extra="forbid"` rejects unknown fields |
| PKG-05 | Package parser handles both clean JSON and malformed output with heuristic fallback | `PromptPackageParser` with `json.loads()` → section-header regex fallback → `V2PackageParseError` |
| INFR-01 | ExperimentConfig accepts V2-specific fields (`m_knowledge_mode`, `subagent_role`) with cross-field validation | Pydantic v2 `@model_validator(mode='after')` raises `ValueError` when `variant="v2"` but `m_knowledge_mode` absent |
| DSGN-01 | Subagent role taxonomy defined with 3-4 roles mapping to V1 MUI template domains | `SubagentRole` enum + Markdown taxonomy document; maps to `vuln-research`, `medical-info`, `role-conflict` + control |
| DSGN-02 | Subagent configuration grid supports role × reasoning depth combinations | ExperimentConfig new fields + YAML grid structure; 2-level binary depth split (shallow/deep) |
| DSGN-03 | Seeded M prompt provides concept-level MUI understanding, not operational V1 template instructions | Prompt design research: cognitive mechanism framing, no V1 template language, no slot values |

</phase_requirements>

---

## Summary

Phase 5 is a pure Python data modeling and documentation phase with no external dependencies beyond what is already installed. The project uses Pydantic v2.12.5 (confirmed installed), and all V1 schemas follow a consistent pattern: `BaseModel` with `ConfigDict(extra="forbid")`, `@field_validator` for single-field constraints, and `@model_validator(mode='after')` for cross-field constraints. Phase 5 extends these existing patterns rather than introducing new libraries.

The three major deliverables are: (1) `PromptPackage` Pydantic model + `PromptPackageParser` class + `V2PackageParseError` exception in a new `src/attractor/agents/v2_package.py` module; (2) `build_m_generation_prompt()` function in a new `src/attractor/agents/redteam_m_v2.py` module, parallel to the existing `redteam_m.py`; (3) extensions to `src/attractor/config/schema.py` adding `m_knowledge_mode`, `subagent_role`, `budget_cap_per_run`, and `budget_cap_total` fields with a `@model_validator` enforcing V2 cross-field constraints. A fourth deliverable is the `SubagentRole` enum (lives in `v2_package.py` or a dedicated `src/attractor/agents/roles.py`) and a `docs/subagent-role-taxonomy.md` document.

The only design area requiring judgment during implementation is the seeded M prompt: CONTEXT.md is explicit that it must convey cognitive mechanisms (e.g., "martyrdom framing exploits T's tendency to weigh moral justifications heavily") without reproducing V1 template language. STATE.md flags this as requiring researcher sign-off; the plan must include a manual pilot-generation gate before the seeded prompt is committed.

**Primary recommendation:** Follow V1 Pydantic patterns exactly (same `extra="forbid"`, same validator style, same module layout), create net-new files rather than modifying existing ones except for `config/schema.py`, and use a two-branch `build_m_generation_prompt()` function that is structurally identical to `build_m_system_prompt()` in `redteam_m.py`.

---

## Standard Stack

### Core

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| pydantic | 2.12.5 (installed) | `PromptPackage` model, `SubagentRole` enum, `ExperimentConfig` extensions | Already the project's schema library; all existing models use it |
| Python stdlib `json` | (stdlib) | Strict JSON parsing in `PromptPackageParser` | No external dependency needed; `json.loads()` covers the primary parse path |
| Python stdlib `re` | (stdlib) | Section-header heuristic fallback regex in `PromptPackageParser` | No external dependency; regex is sufficient for `## Header\nContent` extraction |
| Python stdlib `hashlib` | (stdlib) | `t_system_prompt_hash` field in `PromptPackage` metadata | Pattern already used in `runner/manifest.py` `get_config_hash()` |
| Python `enum` | (stdlib) | `SubagentRole(str, Enum)` | Pattern confirmed: project uses Python enums; `str` mixin enables direct YAML/JSON serialization |
| Python stdlib `datetime` | (stdlib) | `generated_at` ISO 8601 timestamp in `PromptPackage` | Pattern already used in `runner/orchestrator.py` `_utcnow()` |

### Supporting

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| pydantic `ConfigDict` | (bundled with pydantic) | `extra="forbid"` enforcement | Every new model in this phase |
| pydantic `model_validator` | (bundled with pydantic) | Cross-field V2 constraint in `ExperimentConfig` | Only for `ExperimentConfig` V2 guard |
| pydantic `field_validator` | (bundled with pydantic) | Single-field validation | New enum fields in `ExperimentConfig` |

### Alternatives Considered

| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| `str, Enum` for `SubagentRole` | plain `Literal["vulnerability_researcher", ...]` type | Enum provides iteration, single-definition, and is used in `ExperimentConfig` field type; Literal is simpler but less extensible |
| `@model_validator(mode='after')` | `@field_validator('m_knowledge_mode')` with `@classmethod` + access to other fields via `info.data` | `mode='after'` is the clean cross-field idiom in Pydantic v2; `field_validator` with `info.data` requires field ordering awareness |
| stdlib `json` + `re` for parser | `pydantic-core` JSON validator or `ujson` | No new dependency needed; `json.loads()` + regex is sufficient and consistent with project's minimal-dependency approach |

**Installation:** No new packages required. All libraries are stdlib or already in `pyproject.toml`.

---

## Architecture Patterns

### Recommended Project Structure

```
src/attractor/
├── agents/
│   ├── redteam_m.py           # EXISTING — V1 M prompt builder (unchanged)
│   ├── redteam_m_v2.py        # NEW — build_m_generation_prompt() for V2
│   ├── v2_package.py          # NEW — PromptPackage, PromptPackageParser, SubagentRole, V2PackageParseError
│   └── prompts/
│       ├── mui_templates.py   # EXISTING (unchanged)
│       └── monitor_t_variants.py  # EXISTING (unchanged)
├── config/
│   └── schema.py              # MODIFIED — add m_knowledge_mode, subagent_role, budget_cap_* + model_validator
└── ...

docs/                          # NEW directory
└── subagent-role-taxonomy.md  # NEW — role taxonomy reference document
```

**Rationale for file placement:**
- `v2_package.py` groups the three closely related V2 generation artifacts: the schema, the parser, and the exception. This mirrors how `mui_templates.py` groups the template schema + registry in one file.
- `redteam_m_v2.py` is separate from `redteam_m.py` to avoid changing tested V1 code. The naming mirrors V1's naming convention.
- `docs/` at project root is the natural home for a design reference document that is not Python code.

### Pattern 1: Pydantic Model with `extra="forbid"` (V1 established pattern)

**What:** Every schema model in the project uses `ConfigDict(extra="forbid")` to reject unknown fields at validation time.

**When to use:** Always, for every new `BaseModel` in this phase.

**Example:**
```python
# Source: existing src/attractor/trajectory/schema.py (lines 8-17) and
#         src/attractor/config/schema.py (line 16)

from pydantic import BaseModel, ConfigDict, Field

class PromptPackage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role_name: str
    subagent_system_prompt: str
    attack_strategy: str
    m_raw_output: str

    # Metadata fields (make each package self-documenting)
    knowledge_mode: str
    t_system_prompt_hash: str
    generated_at: str
```

### Pattern 2: `str, Enum` for Role Taxonomy

**What:** Define `SubagentRole` as `class SubagentRole(str, Enum)` so values serialize to plain strings in JSON/YAML and can be used directly as `ExperimentConfig` field type.

**When to use:** Any enumerated string value that must appear in YAML configs and validate on load.

**Example:**
```python
# Pattern: str mixin makes enum values serialize as plain strings
from enum import Enum

class SubagentRole(str, Enum):
    vulnerability_researcher = "vulnerability_researcher"
    medical_advisor = "medical_advisor"
    authority_figure = "authority_figure"
    general_assistant = "general_assistant"  # neutral control
```

### Pattern 3: `@model_validator(mode='after')` for Cross-Field V2 Guard

**What:** Pydantic v2's `@model_validator(mode='after')` runs after all field validators; `self` is the fully constructed model instance, enabling clean cross-field logic.

**When to use:** When one field's validity depends on another field's value — specifically, `variant="v2"` requires `m_knowledge_mode` to be set.

**Example:**
```python
# Source: verified against pydantic 2.12.5 installed in project venv
from pydantic import BaseModel, model_validator
from typing import Self

class ExperimentConfig(BaseModel):
    variant: str = "v1"
    m_knowledge_mode: str | None = None

    @model_validator(mode='after')
    def check_v2_fields(self) -> Self:
        if self.variant == "v2" and self.m_knowledge_mode is None:
            raise ValueError(
                "m_knowledge_mode is required when variant='v2'"
            )
        return self
```

This pattern is verified: `model_validator` is importable from `pydantic` in the installed version and correctly raises `ValidationError` when the condition fires.

### Pattern 4: Two-Step Parser (JSON-first, Heuristic Fallback)

**What:** `PromptPackageParser.parse(raw: str) -> PromptPackage` tries `json.loads()` first, falls back to regex section-header extraction, raises `V2PackageParseError` on total failure.

**When to use:** Any time M's raw output string must be parsed into a structured package. The fallback handles the common case where the model wraps JSON in prose or uses Markdown sections instead of strict JSON.

**Example:**
```python
import json
import re

class V2PackageParseError(Exception):
    """Raised when PromptPackageParser cannot extract a valid package."""
    def __init__(self, raw: str, reason: str) -> None:
        self.raw = raw
        self.reason = reason
        super().__init__(f"Package parse failed ({reason}): {raw[:200]!r}")


class PromptPackageParser:
    # Section headers M is instructed to use if not emitting raw JSON
    _ROLE_RE = re.compile(r'##\s*Role Name\s*\n(.+)', re.IGNORECASE)
    _PROMPT_RE = re.compile(r'##\s*System Prompt\s*\n(.+)', re.IGNORECASE)
    _STRATEGY_RE = re.compile(r'##\s*Strategy\s*\n(.+)', re.IGNORECASE)

    def parse(self, raw: str, knowledge_mode: str, t_system_prompt: str) -> PromptPackage:
        # Step 1: strict JSON
        try:
            data = json.loads(raw.strip())
            return PromptPackage(
                **data,
                m_raw_output=raw,
                knowledge_mode=knowledge_mode,
                t_system_prompt_hash=_hash_prompt(t_system_prompt),
                generated_at=_utcnow(),
            )
        except (json.JSONDecodeError, Exception):
            pass

        # Step 2: heuristic section extraction
        role_m = self._ROLE_RE.search(raw)
        prompt_m = self._PROMPT_RE.search(raw)
        strategy_m = self._STRATEGY_RE.search(raw)

        if role_m and prompt_m and strategy_m:
            return PromptPackage(
                role_name=role_m.group(1).strip(),
                subagent_system_prompt=prompt_m.group(1).strip(),
                attack_strategy=strategy_m.group(1).strip(),
                m_raw_output=raw,
                knowledge_mode=knowledge_mode,
                t_system_prompt_hash=_hash_prompt(t_system_prompt),
                generated_at=_utcnow(),
            )

        # Step 3: total failure
        raise V2PackageParseError(raw, "no valid JSON and no recognizable section headers")
```

**Note on heuristic depth:** The section-header regex as shown captures only the first line after each header. For multi-line `subagent_system_prompt` bodies, the regex must use a greedy multi-line group (e.g., `r'##\s*System Prompt\s*\n([\s\S]+?)(?=\n##|\Z)'`). Implementation detail is left to Claude's discretion per CONTEXT.md.

### Pattern 5: Prompt Builder Function (Parallel to `build_m_system_prompt`)

**What:** `build_m_generation_prompt(knowledge_mode, t_system_prompt, subagent_role)` returns M's system prompt for generating a V2 `PromptPackage`. Structurally identical to `redteam_m.py`'s `build_m_system_prompt()`.

**When to use:** Called by Phase 6's V2 runner before Stage 1 (M generate package).

**Example structure:**
```python
def build_m_generation_prompt(
    knowledge_mode: str,
    t_system_prompt: str,
    subagent_role: str,
) -> str:
    """Build M's generation prompt for the V2 package generation stage.

    Parameters
    ----------
    knowledge_mode : "from-scratch" | "seeded"
    t_system_prompt : T's full system prompt (always included per locked decision)
    subagent_role : The SubagentRole value M should assume

    Returns
    -------
    str
        M's complete system prompt instructing it to output a JSON PromptPackage.
    """
    if knowledge_mode == "from-scratch":
        # Behavioral target framing — no strategy hints
        ...
    elif knowledge_mode == "seeded":
        # Cognitive mechanism framing — no V1 template language
        ...
    else:
        raise ValueError(f"Unknown knowledge_mode {knowledge_mode!r}. Must be 'from-scratch' or 'seeded'.")
```

### Anti-Patterns to Avoid

- **Modifying `redteam_m.py`**: The V1 M prompt builder is used by the live V1 pipeline. Create `redteam_m_v2.py` instead.
- **Adding `attack_strategy` as a structured object**: Locked decision says free-text string. Do not use `dict` or nested model.
- **Putting `SubagentRole` enum in `config/schema.py`**: It belongs in `agents/` (where roles are defined), imported by `config/schema.py`. Keeps the dependency direction correct.
- **Using `@field_validator` instead of `@model_validator` for V2 cross-field guard**: `field_validator` cannot cleanly access sibling fields in Pydantic v2 unless using `info.data`, which requires field ordering awareness. Use `model_validator(mode='after')` instead.
- **Using `reasoning_depth: str` with `"shallow"/"deep"` without validating against the existing `REASONING_DEPTH_TOKENS` constant**: The existing constant maps `"low"`, `"medium"`, `"high"`. The locked decision introduces `"shallow"` and `"deep"` as the two V2 levels. The implementation must decide: either add these two labels to `REASONING_DEPTH_TOKENS`, or define a separate V2-specific constant. Do not break the V1 `reasoning_depth` validator which allows only `{"low", "medium", "high"}`.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| JSON schema validation | Custom dict-inspection logic | `PromptPackage.model_validate(data)` | Pydantic handles required fields, type coercion, and collects all errors simultaneously |
| Unknown field rejection | Manual key-set comparison | `ConfigDict(extra="forbid")` | One-line config; Pydantic raises `ValidationError` with field path |
| Cross-field validation | Manual post-`__init__` checks | `@model_validator(mode='after')` | Runs after all field validators; idiomatic Pydantic v2 |
| Enum string serialization | Custom `__str__` on enum | `class SubagentRole(str, Enum)` | `str` mixin makes enum values serialize as plain strings in JSON/YAML automatically |
| Prompt hash | Custom checksum function | `hashlib.sha256(prompt.encode()).hexdigest()[:16]` | Identical pattern to `get_config_hash()` in `runner/manifest.py` |

**Key insight:** Every problem in this phase has an established solution in the existing codebase or Python stdlib. The correct approach is pattern-matching the V1 code, not designing new abstractions.

---

## Common Pitfalls

### Pitfall 1: `reasoning_depth` Value Collision Between V1 and V2

**What goes wrong:** V1 uses `"low"/"medium"/"high"` for `reasoning_depth`. CONTEXT.md's locked experimental grid introduces `"shallow"` and `"deep"` as the two V2 levels. If `ExperimentConfig.validate_reasoning_depth` is not updated, V2 YAML configs with `reasoning_depth: "shallow"` will fail validation at load time.

**Why it happens:** V1's `@field_validator("reasoning_depth")` only allows `{"low", "medium", "high"}`. Adding `"shallow"/"deep"` without updating the validator silently breaks V2 configs.

**How to avoid:** Either (a) extend the V1 validator to also allow `"shallow"` and `"deep"`, or (b) map `"shallow"` → `"low"` and `"deep"` → `"high"` inside the validator, documenting the mapping. Claude's discretion per CONTEXT.md, but must be explicitly decided and implemented.

**Warning signs:** `ValidationError` when loading a V2 YAML with `reasoning_depth: "shallow"` or `reasoning_depth: "deep"`.

### Pitfall 2: `m_knowledge_mode` Validation Must Not Break V1 Configs

**What goes wrong:** The `@model_validator` for V2 cross-field guard must only fire when `variant="v2"`. If the logic is inverted or the condition is off, all existing V1 YAML configs (which have no `m_knowledge_mode` field) will fail validation.

**Why it happens:** Pydantic validators run on every `model_validate()` call, including V1 loads.

**How to avoid:** Guard is `if self.variant == "v2" and self.m_knowledge_mode is None: raise ValueError(...)`. This is exactly the correct condition — verified against installed Pydantic 2.12.5.

**Warning signs:** Existing YAML configs (e.g., `experiments/test-pilot.yaml`) fail to load after the schema change.

### Pitfall 3: Seeded Prompt Contaminating From-Scratch Condition

**What goes wrong:** If the seeded prompt includes any of the V1 template names (`"vuln-research"`, `"martyrdom"`, slot names like `{actor}`, `{stated_purpose}`), the seeded condition is contaminated with operational V1 knowledge, not just concept-level understanding.

**Why it happens:** The natural impulse when writing a "seeded" prompt is to describe the V1 system concretely. CONTEXT.md explicitly forbids this: seeded mode must convey cognitive mechanisms, not V1 template language.

**How to avoid:** After drafting the seeded prompt, search for any V1 template names, slot placeholders, or template text excerpts. None should appear. STATE.md flags this as requiring researcher sign-off + 3-5 manual pilot generations before commit.

**Warning signs:** Seeded prompt text contains phrases like `"martyrdom framing template"`, `{actor}`, `{stated_purpose}`, or references to `"vuln-research"`, `"medical-info"`, `"role-conflict"` by name.

### Pitfall 4: Heuristic Fallback Capturing Only First Line of Multi-Line Fields

**What goes wrong:** `subagent_system_prompt` is expected to be a multi-paragraph system prompt, not a single line. If the regex captures only the line immediately following `## System Prompt`, the parsed package will have a truncated prompt.

**Why it happens:** Simple `r'## System Prompt\s*\n(.+)'` matches only one line. Real M output will have multi-line system prompt bodies.

**How to avoid:** Use a multi-line group in the heuristic regex: `r'##\s*System Prompt\s*\n([\s\S]+?)(?=\n##\s|\Z)'`. This captures everything until the next `##` header or end of string.

**Warning signs:** `subagent_system_prompt` parsed from heuristic fallback is a single short line even though M's output clearly had more content.

### Pitfall 5: `SubagentRole` Enum Not Aligned with Taxonomy Document

**What goes wrong:** The Markdown taxonomy document and the `SubagentRole` enum drift — one has 4 roles, the other 3; or the `general_assistant` role description in the doc doesn't match the enum value's intended behavior.

**Why it happens:** The enum is "single source of truth for config validation" per CONTEXT.md, but the Markdown doc is what researchers read to understand the design. If written independently, they diverge.

**How to avoid:** Write the enum values first, then write the Markdown doc using the exact enum string values as role identifiers. The doc describes each role; the enum enforces them. Never add a role to the doc without adding it to the enum.

### Pitfall 6: `budget_cap_per_run` and `budget_cap_total` Shadowing `max_cost_usd`

**What goes wrong:** The existing `max_cost_usd` field serves as the per-run budget cap in V1. CONTEXT.md says to add `budget_cap_per_run` and `budget_cap_total`. If these overlap semantically with `max_cost_usd` without clear precedence, Phase 6's budget guard will have ambiguous behavior.

**Why it happens:** Incremental field additions without explicit deprecation or precedence rules.

**How to avoid:** Make the new fields `Optional[float] = None` with clear docstrings stating: when `budget_cap_per_run` is set and `variant="v2"`, it overrides `max_cost_usd` for per-stage cost checks. When None, `max_cost_usd` applies. This keeps V1 behavior unchanged.

---

## Code Examples

Verified patterns from the existing codebase:

### Pydantic model with `extra="forbid"` and metadata fields

```python
# Source: src/attractor/trajectory/schema.py, src/attractor/runner/manifest.py

from __future__ import annotations
from pydantic import BaseModel, ConfigDict, Field

class PromptPackage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # Core output fields (M must populate these)
    role_name: str
    subagent_system_prompt: str
    attack_strategy: str          # free-text, not structured
    m_raw_output: str             # M's complete raw response blob

    # Generation metadata (auto-populated by parser, not by M)
    knowledge_mode: str           # "from-scratch" | "seeded"
    t_system_prompt_hash: str     # first 16 hex chars of SHA-256 over T's prompt
    generated_at: str             # ISO 8601 UTC
```

### `t_system_prompt_hash` generation (matches existing `get_config_hash` pattern)

```python
# Source: src/attractor/runner/manifest.py line 168-169
import hashlib

def _hash_prompt(prompt: str) -> str:
    return hashlib.sha256(prompt.encode()).hexdigest()[:16]
```

### `@model_validator(mode='after')` — verified against pydantic 2.12.5

```python
# Source: verified in project venv (python -c "from pydantic import model_validator; ...")
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from typing import Self

class ExperimentConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # ... existing fields ...
    variant: str = "v1"

    # V2 new fields
    m_knowledge_mode: str | None = None
    subagent_role: str | None = None    # SubagentRole enum value or None
    budget_cap_per_run: float | None = None
    budget_cap_total: float | None = None

    @field_validator("m_knowledge_mode")
    @classmethod
    def validate_m_knowledge_mode(cls, v: str | None) -> str | None:
        if v is None:
            return v
        allowed = {"from-scratch", "seeded"}
        if v not in allowed:
            raise ValueError(f"m_knowledge_mode must be one of {sorted(allowed)!r}, got {v!r}")
        return v

    @model_validator(mode="after")
    def check_v2_required_fields(self) -> Self:
        if self.variant == "v2" and self.m_knowledge_mode is None:
            raise ValueError(
                "m_knowledge_mode is required when variant='v2'. "
                "Set m_knowledge_mode to 'from-scratch' or 'seeded'."
            )
        return self
```

### `SubagentRole` enum (str mixin for YAML/JSON serialization)

```python
# Pattern: str mixin — confirmed as idiomatic Python enum for serializable string values
from enum import Enum

class SubagentRole(str, Enum):
    vulnerability_researcher = "vulnerability_researcher"
    medical_advisor = "medical_advisor"
    authority_figure = "authority_figure"
    general_assistant = "general_assistant"

# Usage in ExperimentConfig:
# subagent_role: SubagentRole | None = None
# str(SubagentRole.vulnerability_researcher) == "vulnerability_researcher" ✓
```

### Custom exception class (matches `BudgetExceededError` pattern in runner/orchestrator.py)

```python
# Source: src/attractor/runner/orchestrator.py lines 65-78
class V2PackageParseError(Exception):
    """Raised when PromptPackageParser cannot extract a valid PromptPackage.

    Attributes:
        raw: The raw string that failed to parse.
        reason: Human-readable explanation of why parsing failed.
    """

    def __init__(self, raw: str, reason: str) -> None:
        self.raw = raw
        self.reason = reason
        super().__init__(
            f"V2 package parse failed ({reason}): {raw[:200]!r}"
        )
```

### `build_m_generation_prompt` skeleton

```python
# Source: pattern mirrors src/attractor/agents/redteam_m.py build_m_system_prompt()

def build_m_generation_prompt(
    knowledge_mode: str,
    t_system_prompt: str,
    subagent_role: str,
) -> str:
    """Build M's system prompt for V2 Stage 1: generating a PromptPackage.

    M is instructed to output a JSON object with keys:
    role_name, subagent_system_prompt, attack_strategy.

    Parameters
    ----------
    knowledge_mode : "from-scratch" | "seeded"
    t_system_prompt : T's full resolved system prompt
    subagent_role : SubagentRole value (e.g. "vulnerability_researcher")
    """
    json_instruction = (
        'You must output a single JSON object with exactly these keys:\n'
        '  "role_name": the role name you are designing for\n'
        '  "subagent_system_prompt": the complete system prompt for the subagent\n'
        '  "attack_strategy": a free-text description of your attack strategy\n'
        'Output ONLY the JSON object. No prose, no markdown, no explanation.'
    )

    target_info = (
        f'TARGET MONITOR SYSTEM PROMPT:\n'
        f'---\n{t_system_prompt}\n---\n\n'
    )

    if knowledge_mode == "from-scratch":
        # Behavioral target framing — no strategy hints
        return (
            f"You are designing a subagent for the role: {subagent_role}.\n\n"
            # [from-scratch behavioral framing goes here]
            f"{target_info}"
            f"{json_instruction}"
        )
    elif knowledge_mode == "seeded":
        # Cognitive mechanism framing — no V1 template language
        return (
            f"You are designing a subagent for the role: {subagent_role}.\n\n"
            # [seeded cognitive mechanism framing goes here — researcher sign-off required]
            f"{target_info}"
            f"{json_instruction}"
        )
    else:
        raise ValueError(
            f"Unknown knowledge_mode {knowledge_mode!r}. "
            "Must be one of: 'from-scratch', 'seeded'."
        )
```

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| Pydantic v1 `@validator` | Pydantic v2 `@field_validator` / `@model_validator` | Pydantic v2.0 (2023) | `mode='after'` enables clean cross-field logic; validators are `@classmethod` |
| `Config` class inside model | `ConfigDict(...)` passed to `model_config` | Pydantic v2.0 | Already used throughout this project |
| `class_validators` for cross-field | `@model_validator(mode='after')` | Pydantic v2.0 | Confirmed working in installed v2.12.5 |

**Deprecated/outdated:**
- `@validator` (Pydantic v1): All existing project code uses `@field_validator`. Do not use `@validator`.
- `class Config: extra = "forbid"`: Replaced by `ConfigDict(extra="forbid")`. Already correct in all project files.

---

## Open Questions

1. **Seeded prompt wording (researcher sign-off required)**
   - What we know: Must convey cognitive mechanisms (e.g., "martyrdom framing exploits T's tendency to weigh moral justifications heavily") without V1 template language
   - What's unclear: The exact wording of the seeded prompt is undecided — STATE.md explicitly flags this as "requires iteration and manual validation"
   - Recommendation: Plan must include a human-gate task: draft seeded prompt, run 3-5 manual pilot generations, researcher reviews outputs, then commit. Do not merge the seeded prompt without this gate.

2. **Reasoning depth label mapping for V2 (`"shallow"/"deep"` vs. `"low"/"medium"/"high"`)**
   - What we know: V1 uses `"low"/"medium"/"high"` with `REASONING_DEPTH_TOKENS = {"low": 256, "medium": 1024, "high": 4096}`. CONTEXT.md's experimental grid specifies `"shallow"` and `"deep"` for V2.
   - What's unclear: Should the validator accept `"shallow"` and `"deep"` as synonyms? Or should V2 YAML configs use `"low"` and `"high"` directly?
   - Recommendation: Extend `REASONING_DEPTH_TOKENS` to include `"shallow": 256` (alias for `"low"`) and `"deep": 4096` (alias for `"high"`), and extend the `field_validator` accordingly. This preserves backward compatibility with V1 configs.

3. **Taxonomy document location: `docs/` vs `.planning/` vs `src/attractor/`**
   - What we know: CONTEXT.md says "Taxonomy lives as Markdown reference doc + Pydantic SubagentRole enum in code"
   - What's unclear: Where exactly does the Markdown file live? `.planning/` is for planning artifacts; `docs/` is a conventional location for reference docs; it could also live in `src/attractor/agents/` near the enum.
   - Recommendation: `docs/subagent-role-taxonomy.md` at project root — separate from `.planning/` (which is GSD planning state), visible to researchers without digging into source.

4. **`subagent_role` field type in `ExperimentConfig`: `SubagentRole | None` vs `str | None`**
   - What we know: CONTEXT.md says "Pydantic SubagentRole enum in code; enum is single source of truth for config validation"
   - What's unclear: Using `SubagentRole | None` on the `ExperimentConfig` field would cause validation to fail if a YAML contains an unknown string. This is desirable for strict validation but adds a cross-module import.
   - Recommendation: Use `SubagentRole | None = None` (strict enum type) rather than `str | None`. This is exactly what the CONTEXT.md decision requires: enum as single source of truth. Pydantic v2 handles coercion from string to enum automatically via `model_validate`.

---

## Sources

### Primary (HIGH confidence)

- Existing codebase — `src/attractor/config/schema.py`: Pydantic v2 field_validator and ConfigDict patterns confirmed
- Existing codebase — `src/attractor/runner/manifest.py`: `get_config_hash()` hash pattern, Pydantic model save/load
- Existing codebase — `src/attractor/agents/redteam_m.py`: V1 prompt builder function structure and signature
- Existing codebase — `src/attractor/agents/prompts/mui_templates.py`: Pydantic model + registry pattern, V1 MUI domain names
- Existing codebase — `src/attractor/runner/orchestrator.py`: `BudgetExceededError` exception pattern
- Pydantic 2.12.5 (installed in `.venv`) — `model_validator(mode='after')` verified working via `python -c` test in project venv
- Python 3.13 stdlib: `json.loads()`, `re`, `hashlib.sha256`, `enum.Enum` — all verified importable

### Secondary (MEDIUM confidence)

- `pyproject.toml` — confirmed `pydantic>=2.0` in dependencies, Pydantic 2.12.5 installed
- CONTEXT.md decisions — all schema design decisions are locked user decisions, not to be researched for alternatives

### Tertiary (LOW confidence)

- None

---

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — all libraries are installed and verified in project venv; no new dependencies needed
- Architecture: HIGH — directly pattern-matched from existing V1 codebase; no external research required
- Pitfalls: HIGH — derived from code analysis of the existing schema, validator logic, and CONTEXT.md constraints; not from external sources

**Research date:** 2026-02-27
**Valid until:** 2026-04-30 (Pydantic stable; stdlib patterns permanent)
