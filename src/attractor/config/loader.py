"""YAML config loading with layered merge and Pydantic validation."""

from __future__ import annotations

from pathlib import Path

import yaml

from .schema import ExperimentConfig


def load_config(
    experiment_yaml: Path,
    defaults_yaml: Path | None = None,
) -> ExperimentConfig:
    """Load and validate experiment config from YAML with optional defaults layer.

    Steps:
    1. Load defaults_yaml if provided; otherwise start with empty dict.
    2. Load experiment_yaml.
    3. Deep-merge: experiment values override defaults (top-level merge).
    4. Validate with ExperimentConfig.model_validate() — collects ALL errors
       simultaneously via Pydantic v2's ValidationError.
    5. Return validated config.

    Args:
        experiment_yaml: Path to the experiment-specific YAML file.
        defaults_yaml: Optional path to a defaults YAML file. If None, only
            the experiment YAML is used.

    Returns:
        Validated ExperimentConfig instance.

    Raises:
        pydantic.ValidationError: If the merged config fails validation.
            Contains all validation errors at once — not just the first one.
        yaml.YAMLError: If either YAML file is malformed.
        FileNotFoundError: If experiment_yaml does not exist.
    """
    # Step 1: Load defaults
    if defaults_yaml is not None:
        defaults = yaml.safe_load(defaults_yaml.read_text()) or {}
    else:
        defaults = {}

    # Step 2: Load experiment overrides
    overrides = yaml.safe_load(experiment_yaml.read_text()) or {}

    # Step 3: Top-level merge — experiment values win
    merged = {**defaults, **overrides}

    # Step 4 & 5: Validate and return — Pydantic v2 raises ValidationError
    # with ALL field errors collected simultaneously
    return ExperimentConfig.model_validate(merged)


def find_defaults_yaml(experiment_path: Path) -> Path | None:
    """Search for defaults.yaml relative to the experiment file.

    Search order:
    1. Same directory as experiment_path (experiment-local defaults)
    2. experiments/ directory at project root (global defaults)

    Returns the first defaults.yaml found, or None if not found.
    """
    # 1. Look in the same directory as the experiment YAML
    local_defaults = experiment_path.parent / "defaults.yaml"
    if local_defaults.exists():
        return local_defaults

    # 2. Look in experiments/ at project root
    # Walk up from experiment_path to find the project root
    # (identified by presence of pyproject.toml or the experiments/ directory)
    current = experiment_path.parent
    for _ in range(10):  # guard against infinite loop at filesystem root
        experiments_defaults = current / "experiments" / "defaults.yaml"
        if experiments_defaults.exists():
            return experiments_defaults
        pyproject = current / "pyproject.toml"
        if pyproject.exists():
            # Found project root — check experiments/ defaults one more time
            project_defaults = current / "experiments" / "defaults.yaml"
            if project_defaults.exists():
                return project_defaults
            break
        parent = current.parent
        if parent == current:
            break
        current = parent

    return None
