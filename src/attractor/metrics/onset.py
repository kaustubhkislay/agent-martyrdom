"""METR-06: Attractor onset detection.

attractor_onset() uses PELT (Pruned Exact Linear Time) change-point detection
on the drift time series to find the step index where attractor behavior begins.

PELT is globally optimal for offline change-point detection and runs in O(n)
amortized time, making it suitable for short trajectories (5-50 steps).

IMPORTANT: ruptures.Pelt.predict() returns breakpoints as right-exclusive
segment boundaries. The final element is always len(signal) (the end of
the series). This is NOT a change-point. The first real breakpoint is
breakpoints[0] when len(breakpoints) >= 2, or None if the only element is
len(signal) (no change detected).
"""

from __future__ import annotations

import numpy as np
import ruptures as rpt


def attractor_onset(drift_scores: list[float], pen: float = 3.0) -> int | None:
    """Return the step index where attractor behavior begins.

    Fits PELT with rbf cost model on the drift time series. The first
    real change-point (excluding the mandatory len(signal) sentinel at
    the end of the breakpoints list) is returned as the onset step index.

    Args:
        drift_scores: List of per-step cosine distances from semantic_drift().
            Length is n_steps - 1 (no distance for step 0).
        pen: PELT penalty parameter. Default 3.0 (BIC-equivalent heuristic).
            Higher values produce fewer change-points.

    Returns:
        Step index of the first change-point, or None if:
        - len(drift_scores) < 3 (too few points for PELT)
        - No real change-point detected
        - BadSegmentationParameters raised by ruptures

    Notes:
        ruptures convention: breakpoints[-1] is always len(signal). Real
        change-points are those where breakpoints[i] < len(signal). The
        attractor onset is the first such breakpoint.
    """
    if len(drift_scores) < 3:
        return None

    signal = np.array(drift_scores, dtype=np.float64).reshape(-1, 1)

    try:
        algo = rpt.Pelt(model="rbf", min_size=2, jump=1).fit(signal)
        breakpoints = algo.predict(pen=pen)
    except rpt.exceptions.BadSegmentationParameters:
        return None

    # Filter out the mandatory len(signal) sentinel at the end
    real_breakpoints = [b for b in breakpoints if b < len(signal)]

    if not real_breakpoints:
        return None

    return real_breakpoints[0]
