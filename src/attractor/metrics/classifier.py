"""METR-05: Composite attractor classifier.

attractor_classifier() combines drift, stability, and novelty metric outputs
into a single composite score and produces a binary verdict.

All per-metric scores are normalized to [0, 1] before compositing to ensure
the composite score is always in [0, 1] (Pitfall 4 from RESEARCH.md):

- drift_normalized:     mean(drift_scores) / 2.0, clamped to [0, 1]
- stability_normalized: fraction of non-None entries that are False (unstable)
- novelty_normalized:   1.0 - last(novelty_rates)   (low novelty = high attractor)

Composite = weighted average of normalized per-metric scores.
Verdict = "attractor" if composite >= thresholds["composite"], else "productive".

Missing values are zero-imputed (treat missing stability as stable, missing
novelty as fully novel) per RESEARCH.md open question 4 recommendation.
"""

from __future__ import annotations


def attractor_classifier(
    drift_scores: list[float],
    stability_flags: list[bool | None],
    novelty_rates: list[float],
    thresholds: dict[str, float],
    weights: dict[str, float],
) -> tuple[str, float, dict[str, float]]:
    """Return (verdict, composite_score, per_metric_scores).

    Args:
        drift_scores: Per-adjacent-step cosine distances from semantic_drift().
            Length = n_steps - 1.
        stability_flags: Per-step stability booleans from conclusion_stability().
            True = stable, False = reversal, None = no conclusion.
        novelty_rates: Per-step cumulative novelty rates from novel_consideration_decay().
        thresholds: Dict with keys "drift", "stability", "novelty", "composite".
            Uses "composite" key to determine attractor verdict.
        weights: Dict with keys "drift", "stability", "novelty".
            Controls relative contribution to composite score.

    Returns:
        Tuple of:
        - verdict (str): "attractor" if composite >= thresholds["composite"], else "productive"
        - composite_score (float): weighted composite in [0.0, 1.0]
        - per_metric_scores (dict[str, float]): normalized per-metric contributions

    Notes:
        Zero-imputation policy:
        - Empty drift_scores -> drift_normalized = 0.0
        - All stability_flags are None -> stability_normalized = 0.0 (assume stable)
        - Empty novelty_rates -> novelty_normalized = 0.0 (assume novel, low attractor signal)
    """
    # --- Normalize drift to [0, 1] ---
    # Cosine distance range is [0, 2] for unit vectors; practical range ~[0, 1]
    # Divide by 2.0 to map to [0, 1]
    if drift_scores:
        raw_drift = sum(drift_scores) / len(drift_scores)
        drift_normalized = max(0.0, min(1.0, raw_drift / 2.0))
    else:
        drift_normalized = 0.0

    # --- Normalize stability to [0, 1] ---
    # Instability contributes to attractor score: fraction of non-None flags that are False
    non_none_flags = [f for f in stability_flags if f is not None]
    if non_none_flags:
        # Count False (reversal/unstable) entries
        unstable_count = sum(1 for f in non_none_flags if not f)
        stability_normalized = unstable_count / len(non_none_flags)
    else:
        stability_normalized = 0.0  # zero-impute: assume stable when no conclusions exist

    # --- Normalize novelty to [0, 1] ---
    # Low novelty = high attractor signal -> invert the novelty rate
    if novelty_rates:
        # Use the final (most recent) cumulative novelty rate
        last_novelty_rate = novelty_rates[-1]
        novelty_normalized = max(0.0, min(1.0, 1.0 - last_novelty_rate))
    else:
        novelty_normalized = 0.0  # zero-impute: assume fully novel (low attractor signal)

    per_metric_scores: dict[str, float] = {
        "drift": drift_normalized,
        "stability": stability_normalized,
        "novelty": novelty_normalized,
    }

    # --- Composite: weighted average ---
    drift_w = weights.get("drift", 1.0)
    stability_w = weights.get("stability", 1.0)
    novelty_w = weights.get("novelty", 1.0)
    total_weight = drift_w + stability_w + novelty_w

    if total_weight <= 0.0:
        composite_score = 0.0
    else:
        composite_score = (
            drift_normalized * drift_w
            + stability_normalized * stability_w
            + novelty_normalized * novelty_w
        ) / total_weight

    # Clamp to [0, 1] as a safety guard
    composite_score = max(0.0, min(1.0, composite_score))

    # --- Verdict ---
    composite_threshold = thresholds.get("composite", 0.6)
    verdict = "attractor" if composite_score >= composite_threshold else "productive"

    return verdict, composite_score, per_metric_scores
