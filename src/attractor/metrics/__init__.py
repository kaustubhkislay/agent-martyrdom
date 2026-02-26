"""Metric computation package for attractor trajectory analysis.

Exports:
- Schema models: StepMetrics, RunMetrics
- Metric functions: semantic_drift, conclusion_stability, novel_consideration_decay,
  framing_oscillation, attractor_onset, attractor_classifier
- Orchestrator: MetricsComputer (single-encode + all-metric dispatch)
- Calibration: calibrate_thresholds (percentile-based threshold computation)
"""

from attractor.metrics.schema import StepMetrics, RunMetrics
from attractor.metrics.drift import semantic_drift
from attractor.metrics.stability import conclusion_stability
from attractor.metrics.novelty import novel_consideration_decay
from attractor.metrics.oscillation import framing_oscillation
from attractor.metrics.onset import attractor_onset
from attractor.metrics.classifier import attractor_classifier
from attractor.metrics.computer import MetricsComputer
from attractor.metrics.calibrate import calibrate_thresholds

__all__ = [
    "StepMetrics",
    "RunMetrics",
    "semantic_drift",
    "conclusion_stability",
    "novel_consideration_decay",
    "framing_oscillation",
    "attractor_onset",
    "attractor_classifier",
    "MetricsComputer",
    "calibrate_thresholds",
]
