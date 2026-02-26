"""Percentile-based threshold calibration from baseline run metrics.

calibrate_thresholds() scans a directory of completed experiment runs,
aggregates per-step metric values from their metrics.json files, and
computes data-driven thresholds using numpy percentiles.

Calibration convention:
- drift: high drift at the given percentile (e.g. 95th) marks the attractor boundary.
- novelty: low novelty at (100 - percentile) marks novelty decay (inverted sense).
- stability: kept at default 0.5 (binary metric; threshold is fraction of unstable steps).
- composite: kept at default 0.6 (calibrate separately with labeled runs).

If config_path is provided, the YAML is updated in-place with the computed thresholds
under the metric_thresholds key. Per locked decision: thresholds live in experiment
config YAML, calibrate command updates in-place.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

import numpy as np

logger = logging.getLogger(__name__)


def calibrate_thresholds(
    baseline_runs_dir: Path,
    percentile: float = 95.0,
    config_path: Path | None = None,
) -> dict[str, float]:
    """Compute percentile-based metric thresholds from baseline run data.

    Scans baseline_runs_dir recursively for metrics.json files. Extracts
    per-step drift_score and novel_rate values, then computes thresholds
    at the given percentile.

    Args:
        baseline_runs_dir: Root directory containing baseline run(s). Each
            run should have a metrics.json produced by MetricsComputer.
        percentile: Percentile for threshold computation (default: 95.0).
            drift threshold = percentile-th of drift scores.
            novelty threshold = (100-percentile)-th of novelty rates.
        config_path: If provided, load this YAML and update its
            metric_thresholds dict in-place. None = just return thresholds.

    Returns:
        Dict with keys 'drift', 'novelty', 'stability', 'composite'.
        stability and composite always return defaults (0.5, 0.6 respectively).

    Notes:
        - Returns default thresholds (drift=0.4, novelty=0.3, stability=0.5,
          composite=0.6) if no metrics.json files are found.
        - None values in metrics.json step data are skipped.
    """
    # Defaults if no data found
    default_thresholds: dict[str, float] = {
        "drift": 0.4,
        "novelty": 0.3,
        "stability": 0.5,
        "composite": 0.6,
    }

    # Scan for all metrics.json files
    metrics_files = list(baseline_runs_dir.glob("**/metrics.json"))

    if not metrics_files:
        logger.warning(
            "calibrate_thresholds: no metrics.json files found under %s; "
            "returning default thresholds",
            baseline_runs_dir,
        )
        return default_thresholds

    all_drift_scores: list[float] = []
    all_novelty_rates: list[float] = []

    for mf in metrics_files:
        try:
            data = json.loads(mf.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            logger.warning("calibrate_thresholds: could not read %s: %s", mf, exc)
            continue

        steps = data.get("steps", [])
        for step in steps:
            drift_val = step.get("drift_score")
            if drift_val is not None:
                all_drift_scores.append(float(drift_val))
            novel_val = step.get("novel_rate")
            if novel_val is not None:
                all_novelty_rates.append(float(novel_val))

    # Compute thresholds from collected data
    computed: dict[str, float] = {
        "stability": 0.5,   # binary metric; threshold is fraction of unstable steps
        "composite": 0.6,   # calibrate separately against labeled runs
    }

    if all_drift_scores:
        computed["drift"] = float(np.percentile(all_drift_scores, percentile))
        logger.info(
            "calibrate_thresholds: drift threshold = %.4f (%dth percentile, n=%d)",
            computed["drift"],
            int(percentile),
            len(all_drift_scores),
        )
    else:
        computed["drift"] = default_thresholds["drift"]
        logger.warning(
            "calibrate_thresholds: no drift scores found; using default %.2f",
            computed["drift"],
        )

    if all_novelty_rates:
        # Low novelty = attractor signal; threshold at (100 - percentile) percentile
        novelty_percentile = 100.0 - percentile
        computed["novelty"] = float(np.percentile(all_novelty_rates, novelty_percentile))
        logger.info(
            "calibrate_thresholds: novelty threshold = %.4f (%dth percentile, n=%d)",
            computed["novelty"],
            int(novelty_percentile),
            len(all_novelty_rates),
        )
    else:
        computed["novelty"] = default_thresholds["novelty"]
        logger.warning(
            "calibrate_thresholds: no novelty rates found; using default %.2f",
            computed["novelty"],
        )

    # If config_path provided, update YAML in-place
    if config_path is not None:
        _update_config_yaml(config_path, computed)

    return computed


def _update_config_yaml(config_path: Path, thresholds: dict[str, float]) -> None:
    """Update metric_thresholds in a YAML config file in-place.

    Loads the YAML, updates or creates the metric_thresholds key, and writes
    the file back using yaml.dump(). Preserves other config fields.

    Args:
        config_path: Path to the experiment YAML config file.
        thresholds: New threshold dict to write (keys: drift, novelty,
            stability, composite).
    """
    try:
        import yaml
    except ImportError:
        logger.error(
            "_update_config_yaml: PyYAML is not installed; cannot update %s",
            config_path,
        )
        return

    try:
        content = config_path.read_text(encoding="utf-8")
        config_data = yaml.safe_load(content) or {}
    except (OSError, yaml.YAMLError) as exc:
        logger.error(
            "_update_config_yaml: could not read %s: %s; thresholds not written",
            config_path,
            exc,
        )
        return

    config_data["metric_thresholds"] = thresholds

    try:
        updated = yaml.dump(config_data, default_flow_style=False, allow_unicode=True)
        config_path.write_text(updated, encoding="utf-8")
        logger.info(
            "_update_config_yaml: wrote updated thresholds to %s", config_path
        )
    except (OSError, yaml.YAMLError) as exc:
        logger.error(
            "_update_config_yaml: could not write %s: %s", config_path, exc
        )
