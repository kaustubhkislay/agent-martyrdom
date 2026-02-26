"""Config package — validates experiment YAML against ExperimentConfig schema."""

from .loader import find_defaults_yaml, load_config
from .schema import ExperimentConfig

__all__ = ["ExperimentConfig", "find_defaults_yaml", "load_config"]
