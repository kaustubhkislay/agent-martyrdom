"""Metric computation package for attractor trajectory analysis.

Exports:
- Schema models: StepMetrics, RunMetrics
- Metric functions: all six pure functions (added in Plan 01 Task 2)
"""

from attractor.metrics.schema import StepMetrics, RunMetrics

__all__ = [
    "StepMetrics",
    "RunMetrics",
]
