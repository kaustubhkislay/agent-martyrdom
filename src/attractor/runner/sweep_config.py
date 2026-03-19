"""SweepConfig Pydantic model with grid expansion and cell validation.

Defines the YAML schema researchers write (grid.yaml) and provides
expand_grid() / build_cell_configs() to instantiate all grid cells as
validated ExperimentConfig objects before any API calls are made.
"""

from __future__ import annotations

import itertools
from typing import Any

from pydantic import BaseModel, ConfigDict, model_validator

from attractor.config.schema import ExperimentConfig

# Reserved field names that cannot be used as axis names.
_RESERVED_AXIS_NAMES = frozenset({"sweep_name", "axes"})


class SweepConfig(BaseModel):
    """Schema for a sweep grid.yaml config file.

    Fields declared here (``sweep_name``, ``axes``) are the sweep-specific
    metadata.  All other top-level YAML keys (``model``, ``max_cost_usd``,
    ``variant``, etc.) are captured by ``extra="allow"`` via ``model_extra``
    and merged into every grid cell when instantiating ExperimentConfig.

    Example YAML::

        sweep_name: v2-full-grid
        model: qwen/qwen3-235b-a22b
        max_cost_usd: 5.0
        variant: v2
        num_turns: 1
        attacker_knowledge: white-box
        temperature: 0.0
        axes:
          subagent_role:
            - vulnerability_researcher
            - medical_advisor
          reasoning_depth:
            - low
            - high
          m_knowledge_mode:
            - from-scratch
            - seeded
          seed:
            - 42
            - 99
    """

    model_config = ConfigDict(extra="allow")

    sweep_name: str
    """Human-readable experiment/sweep name (used as experiment_name in all cells)."""

    axes: dict[str, list[Any]]
    """Axis name -> list of values.  The Cartesian product defines all grid cells."""

    @model_validator(mode="after")
    def _validate_axes(self) -> SweepConfig:
        """Enforce axis integrity rules."""
        if not self.axes:
            raise ValueError("'axes' must define at least one axis (dict is empty)")
        for axis_name, values in self.axes.items():
            if axis_name in _RESERVED_AXIS_NAMES:
                raise ValueError(
                    f"Axis name '{axis_name}' is reserved and cannot be used as an axis. "
                    f"Reserved names: {sorted(_RESERVED_AXIS_NAMES)}"
                )
            if not values:
                raise ValueError(
                    f"Axis '{axis_name}' must have at least one value (got empty list)"
                )
        return self


# ---------------------------------------------------------------------------
# Grid expansion
# ---------------------------------------------------------------------------


def expand_grid(sweep_config: SweepConfig) -> list[dict[str, Any]]:
    """Return the Cartesian product of all axis value lists.

    Each element is a dict mapping axis_name -> value for one grid cell.
    Axis insertion order from the YAML is preserved.

    Args:
        sweep_config: Validated SweepConfig instance.

    Returns:
        List of per-cell parameter dicts.  Length equals the product of all
        axis list lengths.
    """
    axis_names = list(sweep_config.axes.keys())
    axis_values = [sweep_config.axes[name] for name in axis_names]

    cells: list[dict[str, Any]] = []
    for combo in itertools.product(*axis_values):
        cells.append(dict(zip(axis_names, combo)))
    return cells


# ---------------------------------------------------------------------------
# Cell config builder
# ---------------------------------------------------------------------------


def build_cell_configs(
    sweep_config: SweepConfig,
) -> tuple[list[ExperimentConfig], list[tuple[dict[str, Any], str]]]:
    """Validate all grid cells and return valid configs plus any errors.

    Merges the base config fields (``sweep_config.model_extra``) with each
    cell's axis params and instantiates each merged dict via
    ``ExperimentConfig.model_validate()``.  This re-runs cross-field
    validators (e.g. ``m_knowledge_mode`` required when ``variant='v2'``).

    Validation errors are collected for ALL cells rather than failing on the
    first invalid cell, so the researcher can see the full error surface at
    once.

    Args:
        sweep_config: Validated SweepConfig instance.

    Returns:
        A tuple of:
        - ``valid_configs``: List of successfully instantiated ExperimentConfig
          objects (one per valid cell).
        - ``errors``: List of ``(cell_params_dict, error_message)`` for each
          cell that failed validation.  Empty if all cells are valid.
    """
    # Base params: everything captured by extra="allow" (all YAML fields
    # except sweep_name and axes which are declared fields).
    base: dict[str, Any] = dict(sweep_config.model_extra or {})
    base["experiment_name"] = sweep_config.sweep_name

    valid_configs: list[ExperimentConfig] = []
    errors: list[tuple[dict[str, Any], str]] = []

    for cell_params in expand_grid(sweep_config):
        merged: dict[str, Any] = {**base, **cell_params}
        try:
            cfg = ExperimentConfig.model_validate(merged)
            valid_configs.append(cfg)
        except Exception as exc:  # noqa: BLE001 — pydantic ValidationError
            errors.append((cell_params, str(exc)))

    return valid_configs, errors
