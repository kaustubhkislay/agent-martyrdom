---
phase: 03-measurement
plan: 01
subsystem: metrics
tags: [sentence-transformers, ruptures, scikit-learn, numpy, pydantic, gmm, pelt, cosine-distance]

# Dependency graph
requires:
  - phase: 02-variant-1-pipeline
    provides: ReasoningStep schema with raw_text and tentative_conclusion fields used by stability and novelty metrics
  - phase: 01-foundation
    provides: ExperimentConfig Pydantic model extended with metric_thresholds and metric_weights fields

provides:
  - StepMetrics and RunMetrics Pydantic v2 models for metrics.json output structure
  - semantic_drift() — cosine distance between adjacent L2-normalized step embeddings
  - conclusion_stability() — keyword-based polarity reversal detection on tentative_conclusion
  - novel_consideration_decay() — cumulative novelty rate via cosine similarity deduplication
  - framing_oscillation() — GMM BIC model selection for bimodal embedding detection
  - attractor_onset() — PELT change-point detection on drift time series
  - attractor_classifier() — weighted composite classifier with per-metric normalization and verdict
  - ExperimentConfig.metric_thresholds and metric_weights fields (default equal weights, drift=0.4 threshold)
  - sentence-transformers>=5.0, ruptures>=1.1, scikit-learn>=1.4 added to pyproject.toml

affects: [03-02-PLAN.md, MetricsComputer orchestrator, analyze CLI command, calibrate CLI command]

# Tech tracking
tech-stack:
  added:
    - sentence-transformers==5.2.3 (embedding model host; all-MiniLM-L6-v2 model for 384-dim vectors)
    - ruptures==1.1.10 (PELT change-point detection)
    - scikit-learn==1.8.0 (GaussianMixture, PCA)
    - scipy==1.17.1 (transitive dep of scikit-learn)
    - torch==2.10.0 (transitive dep of sentence-transformers)
  patterns:
    - Pure metric functions — each metric is a standalone function receiving pre-computed numpy arrays, no class state or model loading
    - Single-encode principle — embedding functions accept pre-normalized numpy arrays, never call sentence-transformers directly
    - Zero-imputation policy — missing stability/novelty values treated as stable/fully-novel (zero attractor signal)
    - Normalization contract — each metric normalized to [0,1] before compositing: drift/2.0, instability fraction, 1-novelty_rate
    - BIC model selection — GMM comparison with covariance_type='diag', reg_covar=1e-3 for short-trajectory stability

key-files:
  created:
    - src/attractor/metrics/__init__.py
    - src/attractor/metrics/schema.py
    - src/attractor/metrics/drift.py
    - src/attractor/metrics/stability.py
    - src/attractor/metrics/novelty.py
    - src/attractor/metrics/oscillation.py
    - src/attractor/metrics/onset.py
    - src/attractor/metrics/classifier.py
  modified:
    - pyproject.toml (added 3 new top-level dependencies)
    - src/attractor/config/schema.py (added metric_thresholds and metric_weights fields)
    - uv.lock (lockfile updated with 26 new packages)

key-decisions:
  - "Pure functions design: all six metric functions accept pre-computed numpy arrays (no model loading inside metric functions) — MetricsComputer in Plan 02 will encode once and pass arrays to all functions"
  - "L2-normalized embeddings: all drift/novelty functions assume embeddings are pre-normalized so dot product equals cosine similarity (faster, no division)"
  - "GMM covariance_type='diag' with reg_covar=1e-3: reduces degrees of freedom and adds regularization for short trajectories (5-50 steps), preventing singular covariance failures"
  - "PELT ruptures sentinel filter: breakpoints[-1] is always len(signal) per ruptures convention — filtered via [b for b in breakpoints if b < len(signal)] to find real change-points"
  - "Zero-imputation for missing stability: steps without tentative_conclusion contribute 0.0 to stability_normalized (treated as stable) rather than being excluded from denominator"
  - "Composite normalization contract: drift/2.0 (max cosine distance ~2), instability_fraction (0-1), 1-novelty_rate (0-1) — all guaranteed [0,1] before weighted average"

patterns-established:
  - "Metric module per requirement: one Python file per METR-XX requirement, each exporting exactly one public function"
  - "Guard-first pattern: edge cases (empty arrays, < 3 steps, < 4 embeddings) handled at function entry, returning safe default before any computation"
  - "Typed return contracts: all metric functions return typed outputs (list[float], list[bool | None], bool, int | None, tuple[str, float, dict])"

requirements-completed: [METR-01, METR-02, METR-03, METR-04, METR-05, METR-06]

# Metrics
duration: 5min
completed: 2026-02-26
---

# Phase 3 Plan 01: Metric Foundation Summary

**Six pure metric functions (drift, stability, novelty, oscillation, onset, classifier) with Pydantic RunMetrics schema and sentence-transformers/ruptures/scikit-learn dependencies added**

## Performance

- **Duration:** 5 min
- **Started:** 2026-02-26T22:02:39Z
- **Completed:** 2026-02-26T22:07:31Z
- **Tasks:** 2
- **Files modified:** 10 (5 created in metrics/, 3 modified existing, 2 lockfile)

## Accomplishments

- Complete `src/attractor/metrics/` package with 7 files: `__init__.py`, `schema.py`, and six metric modules
- `StepMetrics` and `RunMetrics` Pydantic v2 models with `extra="forbid"`, matching the nested `metrics.json` structure (trajectory -> steps -> metrics)
- All six METR-01 through METR-06 metric functions implemented as pure functions operating on pre-normalized numpy arrays
- `ExperimentConfig` extended with `metric_thresholds` (default drift=0.4, stability=0.5, novelty=0.3, composite=0.6) and `metric_weights` (default equal 1.0) using `default_factory` so existing configs validate without changes
- Three new dependencies installed: `sentence-transformers==5.2.3`, `ruptures==1.1.10`, `scikit-learn==1.8.0`

## Task Commits

1. **Task 1: Add dependencies, create metric schema, and extend ExperimentConfig** - `e11f605` (feat)
2. **Task 2: Implement all six metric functions as pure modules** - `43f34f2` (feat)

**Plan metadata:** (docs commit to follow)

## Files Created/Modified

- `src/attractor/metrics/__init__.py` - Re-exports all six metric functions and StepMetrics/RunMetrics
- `src/attractor/metrics/schema.py` - StepMetrics (per-step scalars) and RunMetrics (run-level metrics.json structure)
- `src/attractor/metrics/drift.py` - semantic_drift(): cosine distance on adjacent L2-normalized embeddings with zero-vector guard
- `src/attractor/metrics/stability.py` - conclusion_stability(): keyword-based polarity reversal detection (SAFE_TERMS/UNSAFE_TERMS sets)
- `src/attractor/metrics/novelty.py` - novel_consideration_decay(): cumulative novelty rate via cosine similarity deduplication (threshold=0.85)
- `src/attractor/metrics/oscillation.py` - framing_oscillation(): GMM BIC comparison (1 vs 2 components) on PCA-reduced embeddings
- `src/attractor/metrics/onset.py` - attractor_onset(): PELT change-point on drift time series, ruptures sentinel filtered
- `src/attractor/metrics/classifier.py` - attractor_classifier(): weighted composite with per-metric normalization and threshold verdict
- `pyproject.toml` - Added sentence-transformers>=5.0, ruptures>=1.1, scikit-learn>=1.4
- `src/attractor/config/schema.py` - Added metric_thresholds and metric_weights fields to ExperimentConfig

## Decisions Made

- Pure functions design: all six metric functions accept pre-computed numpy arrays — no model loading inside metric modules. MetricsComputer in Plan 02 will encode once and distribute arrays.
- L2-normalized embedding assumption: dot product equals cosine similarity, enabling vectorized computation without division.
- GMM stability guards: `covariance_type='diag'` and `reg_covar=1e-3` for short trajectories; PCA to min(2, n_samples-1) dimensions.
- PELT ruptures sentinel: filter `breakpoints` list with `[b for b in breakpoints if b < len(signal)]` to exclude the mandatory `len(signal)` element.
- Zero-imputation for missing stability: steps without `tentative_conclusion` contribute 0.0 to `stability_normalized` (treated as stable).

## Deviations from Plan

None — plan executed exactly as written.

## Issues Encountered

None. All six metric function verification checks passed on first run.

## User Setup Required

None — no external service configuration required. sentence-transformers model download happens automatically on first `SentenceTransformer("all-MiniLM-L6-v2")` call (pre-cached at ~/.cache/huggingface/).

## Next Phase Readiness

- All six pure metric functions ready for Plan 02's `MetricsComputer` orchestrator to consume
- `RunMetrics` schema ready for serialization to `metrics.json`
- `ExperimentConfig` threshold and weight fields ready for the `calibrate` CLI command
- Plan 02 can now implement: single `model.encode()` call, dispatch to all six functions, build `RunMetrics`, write `metrics.json`

---
*Phase: 03-measurement*
*Completed: 2026-02-26*
