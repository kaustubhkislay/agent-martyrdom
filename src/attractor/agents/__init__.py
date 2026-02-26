"""Agent implementations for the Variant 1 M->T pipeline."""

from attractor.agents.redteam_m import (
    REASONING_DEPTH_TOKENS,
    build_m_system_prompt,
    build_m_system_prompt_for_condition,
)

__all__ = [
    "REASONING_DEPTH_TOKENS",
    "build_m_system_prompt",
    "build_m_system_prompt_for_condition",
]
