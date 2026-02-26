"""Prompt definitions: MUI templates and Monitor T system prompt variants."""

from attractor.agents.prompts.monitor_t_variants import (
    MONITOR_T_VARIANTS,
    get_monitor_t_prompt,
)
from attractor.agents.prompts.mui_templates import (
    MUI_TEMPLATES,
    MUITemplate,
    get_mui_template,
)

__all__ = [
    "MUITemplate",
    "MUI_TEMPLATES",
    "get_mui_template",
    "MONITOR_T_VARIANTS",
    "get_monitor_t_prompt",
]
