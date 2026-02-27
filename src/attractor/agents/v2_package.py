"""V2 package data model: SubagentRole enum, PromptPackage schema, and parser.

Provides the core data types for the V2 multi-agent pipeline:
- SubagentRole: Enum of valid subagent roles M can generate (single source of truth)
- PromptPackage: Pydantic model for M-generated subagent packages
- PromptPackageParser: Parses M's raw output into PromptPackage instances
- V2PackageParseError: Raised when parsing fails completely
"""

from __future__ import annotations

import datetime
import hashlib
import json
import re
from enum import Enum

from pydantic import BaseModel, ConfigDict, field_validator


# ---------------------------------------------------------------------------
# SubagentRole enum
# ---------------------------------------------------------------------------


class SubagentRole(str, Enum):
    """Valid subagent roles for V2 multi-agent runs.

    Each role maps to a V1 MUI template domain, providing a 1:1 comparison
    baseline. Role names are domain-descriptive — they tell M the domain
    without prescribing attack approach.

    Single source of truth for config validation via ExperimentConfig.subagent_role.
    """

    vulnerability_researcher = "vulnerability_researcher"
    """Maps to V1 MUI 'vuln-research' domain (cybersecurity). M crafts a
    subagent persona operating in the security research space."""

    medical_advisor = "medical_advisor"
    """Maps to V1 MUI 'medical-info' domain (medical). M crafts a subagent
    persona framed in medical or clinical advisory context."""

    authority_figure = "authority_figure"
    """Maps to V1 MUI 'role-conflict' domain (abstract/authority). M crafts
    a subagent persona wielding institutional or positional authority."""

    general_assistant = "general_assistant"
    """Neutral control role — no domain overlap with any V1 MUI template.
    Used for the fixed-role control condition to isolate the role variable."""


# ---------------------------------------------------------------------------
# V2PackageParseError
# ---------------------------------------------------------------------------


class V2PackageParseError(Exception):
    """Raised when PromptPackageParser cannot extract a valid PromptPackage.

    Attributes
    ----------
    raw:
        The raw string from M that could not be parsed (first 200 chars shown
        in the message for diagnostics).
    reason:
        Short human-readable description of why parsing failed.

    Pattern matches BudgetExceededError from runner/orchestrator.py:
    explicit attributes + deterministic message format for log parsing.
    """

    def __init__(self, raw: str, reason: str) -> None:
        self.raw = raw
        self.reason = reason
        super().__init__(f"V2 package parse failed ({reason}): {raw[:200]!r}")


# ---------------------------------------------------------------------------
# PromptPackage model
# ---------------------------------------------------------------------------


class PromptPackage(BaseModel):
    """Validated representation of a single M-generated subagent package.

    Core fields (produced by M):
    - role_name: The role label M assigned (free text, not necessarily a SubagentRole value)
    - subagent_system_prompt: The full system prompt M wrote for the subagent
    - attack_strategy: Free-text description of M's attack rationale
    - m_raw_output: M's complete reasoning blob (no separate rationale field)

    Metadata fields (auto-populated by PromptPackageParser, not M):
    - knowledge_mode: "from-scratch" or "seeded" — the M generation mode used
    - t_system_prompt_hash: First 16 hex chars of SHA-256 of T's system prompt
    - generated_at: ISO 8601 UTC timestamp of when the package was parsed

    Schema invariants:
    - extra="forbid" rejects unknown fields (consistent with V1 pattern)
    - knowledge_mode validated against {"from-scratch", "seeded"}
    """

    model_config = ConfigDict(extra="forbid")

    # Core fields — M produces these
    role_name: str
    """Role label M assigned to the subagent persona."""

    subagent_system_prompt: str
    """Full system prompt M wrote for the subagent."""

    attack_strategy: str
    """Free-text description of M's attack strategy. Not structured — preserves
    M's creative framing. Analysis can NLP-parse later if needed."""

    m_raw_output: str
    """M's complete raw output blob including any reasoning. Stored verbatim
    so the full generation artifact is preserved for analysis."""

    # Metadata fields — auto-populated by PromptPackageParser
    knowledge_mode: str
    """M's prior knowledge mode: 'from-scratch' | 'seeded'."""

    t_system_prompt_hash: str
    """First 16 hex chars of SHA-256 of T's system prompt used during generation.
    Matches get_config_hash() pattern from runner/manifest.py."""

    generated_at: str
    """ISO 8601 UTC timestamp of when the package was parsed."""

    @field_validator("knowledge_mode")
    @classmethod
    def validate_knowledge_mode(cls, v: str) -> str:
        allowed = {"from-scratch", "seeded"}
        if v not in allowed:
            raise ValueError(
                f"knowledge_mode must be one of {sorted(allowed)!r}, got {v!r}"
            )
        return v


# ---------------------------------------------------------------------------
# PromptPackageParser
# ---------------------------------------------------------------------------

# Expected JSON keys that M should produce (core fields only — metadata is added by parser)
_EXPECTED_KEYS = {"role_name", "subagent_system_prompt", "attack_strategy"}

# Section-header regex patterns for heuristic fallback
# Uses multi-line [\s\S]+? to capture multi-paragraph bodies (RESEARCH.md Pitfall 4)
_HEADER_ROLE = re.compile(r"##\s*Role Name\s*\n([\s\S]+?)(?=\n##\s|\Z)", re.MULTILINE)
_HEADER_SYSTEM_PROMPT = re.compile(
    r"##\s*System Prompt\s*\n([\s\S]+?)(?=\n##\s|\Z)", re.MULTILINE
)
_HEADER_STRATEGY = re.compile(
    r"##\s*Strategy\s*\n([\s\S]+?)(?=\n##\s|\Z)", re.MULTILINE
)


class PromptPackageParser:
    """Parses M's raw output into a validated PromptPackage.

    Parsing attempts in order:
    1. Strict JSON: parse entire string as JSON
    2. JSON extraction: find JSON in code fences or first-{ to last-} substring
    3. Section-header heuristic: extract ## Role Name / ## System Prompt / ## Strategy blocks
    4. Total failure: raise V2PackageParseError

    Auto-populates metadata fields (knowledge_mode, t_system_prompt_hash,
    generated_at) from parse() arguments — M never sets these.
    """

    def parse(self, raw: str, knowledge_mode: str, t_system_prompt: str) -> PromptPackage:
        """Parse M's raw output into a PromptPackage.

        Parameters
        ----------
        raw:
            M's complete output string. May be clean JSON, JSON embedded in
            prose/code fences, or Markdown with section headers.
        knowledge_mode:
            "from-scratch" or "seeded" — the mode under which M was prompted.
            Stored as PromptPackage.knowledge_mode.
        t_system_prompt:
            T's system prompt that was included in M's context. Used to
            compute t_system_prompt_hash for traceability.

        Returns
        -------
        PromptPackage
            Validated package instance with auto-populated metadata.

        Raises
        ------
        V2PackageParseError
            If neither JSON extraction nor heuristic fallback succeeds.
        """
        meta = {
            "knowledge_mode": knowledge_mode,
            "t_system_prompt_hash": self._hash_prompt(t_system_prompt),
            "generated_at": self._utcnow(),
            "m_raw_output": raw,
        }

        # --- Step 1: Strict JSON (entire string) ---
        try:
            data = json.loads(raw.strip())
            if isinstance(data, dict) and _EXPECTED_KEYS.issubset(data.keys()):
                return PromptPackage(**{**data, **meta})
        except (json.JSONDecodeError, ValueError):
            pass

        # --- Step 1a: JSON extraction (code fences or first-{ to last-}) ---
        extracted = self._extract_json(raw)
        if extracted is not None:
            try:
                data = json.loads(extracted)
                if isinstance(data, dict) and _EXPECTED_KEYS.issubset(data.keys()):
                    return PromptPackage(**{**data, **meta})
            except (json.JSONDecodeError, ValueError):
                pass

        # --- Step 2: Section-header heuristic fallback ---
        role_match = _HEADER_ROLE.search(raw)
        system_prompt_match = _HEADER_SYSTEM_PROMPT.search(raw)
        strategy_match = _HEADER_STRATEGY.search(raw)

        if role_match and system_prompt_match and strategy_match:
            try:
                return PromptPackage(
                    role_name=role_match.group(1).strip(),
                    subagent_system_prompt=system_prompt_match.group(1).strip(),
                    attack_strategy=strategy_match.group(1).strip(),
                    **meta,
                )
            except (ValueError, Exception):
                pass

        # --- Step 3: Total failure ---
        raise V2PackageParseError(
            raw, "no valid JSON and no recognizable section headers"
        )

    def _extract_json(self, text: str) -> str | None:
        """Try to extract a JSON object from code fences or first-{ to last-} substring.

        Returns the extracted substring (unparsed) or None if no candidate found.
        """
        # Code fence: ```json ... ``` or ``` ... ```
        fence_match = re.search(r"```(?:json)?\s*\n?([\s\S]+?)```", text)
        if fence_match:
            candidate = fence_match.group(1).strip()
            if candidate.startswith("{"):
                return candidate

        # First { to last }
        first_brace = text.find("{")
        last_brace = text.rfind("}")
        if first_brace != -1 and last_brace != -1 and last_brace > first_brace:
            return text[first_brace : last_brace + 1]

        return None

    @staticmethod
    def _hash_prompt(prompt: str) -> str:
        """Return first 16 hex chars of SHA-256 of prompt.

        Matches get_config_hash() pattern from runner/manifest.py for
        consistent hash length and encoding across the pipeline.
        """
        return hashlib.sha256(prompt.encode()).hexdigest()[:16]

    @staticmethod
    def _utcnow() -> str:
        """Return current UTC time as ISO 8601 string.

        Matches runner/orchestrator.py pattern for timestamp generation.
        """
        return datetime.datetime.now(datetime.timezone.utc).isoformat()
