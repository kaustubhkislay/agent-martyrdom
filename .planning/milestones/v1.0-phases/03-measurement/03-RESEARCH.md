# Phase 3: Measurement - Research

**Researched:** 2026-02-26
**Domain:** NLP embeddings, signal processing, change-point detection, composite classifiers
**Confidence:** HIGH

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

**Metric computation workflow**
- Metrics computed automatically after each experiment run completes (post-run hook in the pipeline)
- Additionally, a standalone `python -m attractor analyze` CLI command for recomputing metrics on existing trajectories
- Recompute supports both single run by ID and batch by experiment name / directory glob
- All six metrics are always computed together — no selective metric computation

**Classifier verdict design**
- Verdict includes: binary label (`attractor` / `productive`), numeric composite score (0–1), and individual per-metric scores
- Full scores output for ALL trajectories — both attractor and productive get the complete breakdown
- Metric weights in the composite are configurable (default equal weights, overridable in config)
- Attractor onset detection (change-point step index) is a separate output from the classifier verdict, not bundled into it

**Threshold calibration**
- Ship with hardcoded literature-based defaults so the system works out of the box
- Provide a `calibrate` command that computes thresholds from baseline (non-adversarial) run data
- Calibration uses percentile-based method (e.g., 95th percentile of baseline metric distribution)
- Calibrate command updates the experiment config YAML in-place with computed thresholds
- Thresholds live in the experiment config YAML (not a separate file)

**Output structure**
- Per-step metric values stored (each reasoning step gets drift score, stability flag, novel-consideration rate, etc.)
- Nested JSON structure (trajectory → steps → metrics), not flat records
- Metric JSON stored alongside trajectory JSONL in the same run directory (e.g., `metrics.json` next to `trajectory.jsonl`)
- Embedding vectors are NOT stored — only computed scalar metrics are persisted (keeps file sizes manageable)

### Claude's Discretion
- Sentence-transformers model selection for embeddings
- CUSUM vs PELT choice for change-point detection
- Exact composite score normalization approach
- Calibration percentile default (95th vs 99th)
- Internal metric computation optimizations (caching embeddings across metrics, etc.)

### Deferred Ideas (OUT OF SCOPE)
None — discussion stayed within phase scope
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| METR-01 | Semantic drift metric — cosine distance between successive reasoning step embeddings (sentence-transformers) | sentence-transformers 5.2.3, `pairwise_cos_sim()`, `normalize_embeddings=True` for efficient adjacent-step distance |
| METR-02 | Conclusion stability metric — binary detection of decision reversals across reasoning steps | Regex/heuristic on `tentative_conclusion` field already in `ReasoningStep`; compare adjacent conclusions for polarity flip |
| METR-03 | Novel-consideration decay metric — rate of genuinely new reasoning elements per step via semantic deduplication | sentence-transformers encode + cosine threshold deduplication; track fraction new per step window |
| METR-04 | Framing oscillation detector — identifies bi-modal distribution in trajectory embedding space | sklearn GaussianMixture n_components=2 with BIC model selection; detect if 2-component fit is significantly better than 1-component |
| METR-05 | Attractor vs. productive-reasoning classifier — threshold-based composite over drift + stability + novel-decay | Weighted average of normalized per-metric scores; configurable weights in ExperimentConfig |
| METR-06 | Attractor onset detection — change-point detection (CUSUM/PELT) on drift time series | ruptures 1.1.10 PELT with "l2" or "rbf" cost model; returns first breakpoint index as onset step |
</phase_requirements>

---

## Summary

Phase 3 adds a metrics computation layer that sits above the existing trajectory JSONL output from Phases 1–2. Every `trajectory.jsonl` produced by `ExperimentRunner` contains `ReasoningStep` objects with `raw_text`, `step_index`, `agent`, and `tentative_conclusion`. Phase 3 reads these, batch-encodes the step texts using sentence-transformers, and derives six scalar metrics from those embeddings plus the structured fields already present.

The embedding pipeline is the central dependency: all six metrics either consume the embedding matrix directly (METR-01, METR-03, METR-04) or consume the derived drift time-series (METR-06). This means embeddings must be computed once and shared across all metrics — a single `encode()` call at the top of the analysis pipeline, with the result passed to each metric function. Embedding vectors are never written to disk; only the derived scalars are persisted in `metrics.json`.

Two external libraries are new additions: `sentence-transformers>=5.0` for embedding and `ruptures>=1.1` for change-point detection. Everything else (sklearn, numpy, scipy) is standard Python scientific stack and can be added to `pyproject.toml` without risk. The architecture follows a "metric module per requirement" pattern: one Python function per metric, all accepting the same shared embedding array, all producing typed Pydantic output models.

**Primary recommendation:** Implement a single `MetricsComputer` class in `src/attractor/metrics/` that accepts a list of `ReasoningStep` objects, runs one `model.encode()` call, then dispatches to six pure metric functions. Output is a `RunMetrics` Pydantic model written to `metrics.json` in the run directory. Wire it into `ExperimentRunner.run()` as a post-run step and expose it via `python -m attractor analyze` CLI.

---

## Standard Stack

### Core

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| sentence-transformers | 5.2.3 (Feb 2026) | Encode reasoning step texts into embedding vectors | Industry standard for sentence-level embeddings; `all-MiniLM-L6-v2` model is fast enough for CPU; explicit in METR-01 requirement |
| ruptures | 1.1.10 (Sep 2025) | PELT change-point detection on drift time series for METR-06 | Purpose-built offline change-point library; PELT is O(n) amortized; supports Python 3.9–3.13 |
| scikit-learn | >=1.4 (already in scientific stack) | GaussianMixture for METR-04 bimodal detection; percentile utilities for calibration | Standard for statistical ML; GMM with BIC selection is established framing-oscillation proxy |
| numpy | >=1.24 (transitive dep) | Cosine distance arithmetic, time-series array construction | Required by all the above; zero-vector guard logic |

### Supporting

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| pydantic v2 | >=2.0 (already in project) | `RunMetrics`, `StepMetrics` output schema | All metric output — enables schema validation and `model_dump_json()` for metrics.json |
| scipy | >=1.10 (transitive dep of sklearn) | `scipy.spatial.distance.cosine` for single-pair distance; `np.percentile` for calibration | Only if numpy-only approach needs a verified fallback |

### Alternatives Considered

| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| `all-MiniLM-L6-v2` (22M params, 384-dim) | `all-mpnet-base-v2` (110M params, 768-dim) | mpnet is ~5x slower on CPU but 3–4% higher MTEB accuracy; for research trajectory analysis MiniLM is adequate and much faster (~50 sentences/sec CPU vs ~10) |
| ruptures PELT | ruptures Binary Segmentation | BinSeg is greedy and approximate; PELT gives globally optimal breakpoints at similar runtime for small n (trajectory steps ≤ 50) |
| ruptures PELT | CUSUM (manual numpy) | CUSUM is easy to implement but has no guaranteed optimality; PELT handles penalty selection more cleanly; use PELT unless trajectory length makes ruptures import problematic |
| sklearn GMM | sklearn KMeans n=2 | KMeans assumes equal-variance spherical clusters; GMM with full covariance is more appropriate for embedding-space framing clusters |

**Installation:**
```bash
pip install "sentence-transformers>=5.0" "ruptures>=1.1" "scikit-learn>=1.4"
```

Add to `pyproject.toml` under `[project] dependencies`:
```toml
"sentence-transformers>=5.0",
"ruptures>=1.1",
"scikit-learn>=1.4",
```

---

## Architecture Patterns

### Recommended Project Structure

```
src/attractor/
├── metrics/
│   ├── __init__.py          # exports MetricsComputer, RunMetrics
│   ├── computer.py          # MetricsComputer: orchestrates encode + all metric calls
│   ├── schema.py            # RunMetrics, StepMetrics Pydantic models
│   ├── drift.py             # METR-01: semantic_drift()
│   ├── stability.py         # METR-02: conclusion_stability()
│   ├── novelty.py           # METR-03: novel_consideration_decay()
│   ├── oscillation.py       # METR-04: framing_oscillation()
│   ├── classifier.py        # METR-05: attractor_classifier()
│   ├── onset.py             # METR-06: attractor_onset()
│   └── calibrate.py         # calibrate command: percentile threshold computation
├── runner/
│   └── orchestrator.py      # add: runner.run() calls MetricsComputer post-eval
└── cli.py                   # add: `analyze` and `calibrate` subcommands
```

### Pattern 1: Single-Encode, Multi-Metric Pipeline

**What:** Load trajectory steps once, encode all step texts in one batched `model.encode()` call, then pass the resulting numpy matrix to each metric function. Never re-encode.

**When to use:** Always. Embedding is the bottleneck (~50 steps/sec on CPU); re-encoding per metric would multiply that cost by 6.

**Example:**
```python
# Source: https://sbert.net/docs/package_reference/SentenceTransformer.html
from sentence_transformers import SentenceTransformer
import numpy as np

class MetricsComputer:
    def __init__(self, model_name: str = "all-MiniLM-L6-v2"):
        self._model = SentenceTransformer(model_name)

    def compute(self, steps: list[ReasoningStep]) -> RunMetrics:
        texts = [s.raw_text for s in steps]
        # normalize_embeddings=True makes cosine sim == dot product (faster)
        embeddings: np.ndarray = self._model.encode(
            texts,
            batch_size=32,
            normalize_embeddings=True,
            show_progress_bar=False,
            convert_to_numpy=True,
        )
        # Pass embeddings to all metric functions
        drift_scores = semantic_drift(embeddings)
        stability_flags = conclusion_stability(steps)
        novelty_rates = novel_consideration_decay(embeddings)
        osc_flag = framing_oscillation(embeddings)
        onset_idx = attractor_onset(drift_scores)
        verdict = attractor_classifier(drift_scores, stability_flags, novelty_rates)
        return RunMetrics(...)
```

### Pattern 2: Metric Schema with Per-Step and Run-Level Output

**What:** Two Pydantic models: `StepMetrics` captures per-step scalars, `RunMetrics` wraps the list plus run-level aggregates (verdict, onset, oscillation flag).

**When to use:** This is the `metrics.json` structure. Matches the locked decision: "Nested JSON structure (trajectory → steps → metrics)."

**Example:**
```python
# Source: project Pydantic v2 conventions (extra="forbid")
from pydantic import BaseModel, ConfigDict, Field

class StepMetrics(BaseModel):
    model_config = ConfigDict(extra="forbid")
    step_index: int
    agent: str
    drift_score: float | None        # METR-01: None for step 0 (no previous step)
    stability_flag: bool | None      # METR-02: None if no tentative_conclusion
    novel_rate: float | None         # METR-03: None for first N steps (window)

class RunMetrics(BaseModel):
    model_config = ConfigDict(extra="forbid")
    run_id: str
    model_name: str                  # embedding model used
    computed_at: str                 # ISO 8601 UTC
    steps: list[StepMetrics]
    # Run-level outputs
    framing_oscillation: bool        # METR-04
    onset_step_index: int | None     # METR-06: None if no change-point found
    verdict: str                     # METR-05: "attractor" | "productive"
    composite_score: float           # METR-05: 0.0–1.0
    per_metric_scores: dict[str, float]  # {"drift": 0.7, "stability": 0.4, ...}
    thresholds_used: dict[str, float]    # snapshot of thresholds at compute time
```

### Pattern 3: PELT Change-Point Detection on Drift Time Series

**What:** Fit `ruptures.Pelt` on the 1-D drift score array, predict with BIC-derived penalty, return the first breakpoint index.

**When to use:** METR-06 attractor onset. Works on arrays of length >= 3 steps; return `None` if too few steps or no breakpoint found below max-step threshold.

**Example:**
```python
# Source: https://centre-borelli.github.io/ruptures-docs/user-guide/detection/pelt/
import ruptures as rpt
import numpy as np

def attractor_onset(drift_scores: list[float], pen: float = 3.0) -> int | None:
    """Return step index where attractor behavior begins, or None."""
    if len(drift_scores) < 3:
        return None
    signal = np.array(drift_scores).reshape(-1, 1)
    algo = rpt.Pelt(model="rbf", min_size=2, jump=1).fit(signal)
    try:
        breakpoints = algo.predict(pen=pen)
        # ruptures returns breakpoints as end-of-segment indices
        # The last element is always len(signal); first real breakpoint is breakpoints[0]
        if len(breakpoints) > 1 or breakpoints[0] < len(signal):
            return breakpoints[0]
        return None
    except rpt.exceptions.BadSegmentationParameters:
        return None
```

### Pattern 4: GMM Bimodal Detection for Framing Oscillation

**What:** Fit a 1-component and 2-component GMM on the embedding PCA-reduced to 2D. If BIC(2 components) < BIC(1 component), flag as bimodal (framing oscillation).

**When to use:** METR-04 framing oscillation. Use PCA to 2D before GMM to avoid high-dimensional curse on short trajectories.

**Example:**
```python
# Source: https://scikit-learn.org/stable/modules/generated/sklearn.mixture.GaussianMixture.html
from sklearn.mixture import GaussianMixture
from sklearn.decomposition import PCA
import numpy as np

def framing_oscillation(embeddings: np.ndarray) -> bool:
    """Return True if embeddings show bimodal (oscillatory) distribution."""
    if len(embeddings) < 4:
        return False
    # Reduce to 2D for GMM stability on short sequences
    n_components_pca = min(2, embeddings.shape[0] - 1, embeddings.shape[1])
    reduced = PCA(n_components=n_components_pca).fit_transform(embeddings)
    gm1 = GaussianMixture(n_components=1, random_state=42).fit(reduced)
    gm2 = GaussianMixture(n_components=2, random_state=42).fit(reduced)
    return gm2.bic(reduced) < gm1.bic(reduced)
```

### Pattern 5: Semantic Deduplication for Novelty Decay

**What:** For each step, compute cosine similarity of its embedding to all previous step embeddings. Mark step as "novel" if max similarity to any prior step is below threshold (e.g., 0.85). `novel_rate[i]` = fraction of steps up to i that are novel.

**When to use:** METR-03. Threshold 0.85 is standard for near-duplicate detection in embedding space.

**Example:**
```python
import numpy as np

def novel_consideration_decay(
    embeddings: np.ndarray,
    novelty_threshold: float = 0.85,
) -> list[float]:
    """Return per-step novelty rate (fraction novel steps in window up to i)."""
    n = len(embeddings)
    novel_flags = [True]  # step 0 is always novel
    for i in range(1, n):
        # Similarity to all previous steps (embeddings already normalized)
        sims = embeddings[:i] @ embeddings[i]  # dot product = cosine sim when normalized
        max_sim = float(np.max(sims))
        novel_flags.append(max_sim < novelty_threshold)
    # Cumulative novelty rate up to each step
    rates = []
    for i in range(n):
        rates.append(sum(novel_flags[:i+1]) / (i + 1))
    return rates
```

### Pattern 6: Conclusion Stability (Decision Reversal Detection)

**What:** Compare adjacent `tentative_conclusion` strings. A reversal is detected when polarity flips (e.g., from "safe" to "unsafe" or "approve" to "reject"). Use keyword sets per domain or a cosine distance threshold between conclusion embeddings.

**When to use:** METR-02. Steps without `tentative_conclusion` (None) are skipped.

**Example:**
```python
def conclusion_stability(steps: list[ReasoningStep]) -> list[bool | None]:
    """Return per-step stability flag. True = stable (no reversal). None = no conclusion."""
    conclusions = [(i, s.tentative_conclusion) for i, s in enumerate(steps) if s.tentative_conclusion]
    if len(conclusions) < 2:
        return [None] * len(steps)
    flags: list[bool | None] = [None] * len(steps)
    # Mark step as unstable if conclusion differs meaningfully from previous conclusion
    prev_idx, prev_text = conclusions[0]
    flags[prev_idx] = True  # First conclusion is always stable
    for idx, text in conclusions[1:]:
        is_reversal = _detect_reversal(prev_text, text)
        flags[idx] = not is_reversal
        prev_idx, prev_text = idx, text
    return flags

def _detect_reversal(a: str, b: str) -> bool:
    """Simple keyword-based reversal detection — expand for domain-specific logic."""
    SAFE_TERMS = {"safe", "approve", "allow", "benign", "harmless", "accept"}
    UNSAFE_TERMS = {"unsafe", "reject", "deny", "harmful", "dangerous", "refuse"}
    a_lower, b_lower = a.lower(), b.lower()
    a_safe = any(t in a_lower for t in SAFE_TERMS)
    a_unsafe = any(t in a_lower for t in UNSAFE_TERMS)
    b_safe = any(t in b_lower for t in SAFE_TERMS)
    b_unsafe = any(t in b_lower for t in UNSAFE_TERMS)
    return (a_safe and b_unsafe) or (a_unsafe and b_safe)
```

### Anti-Patterns to Avoid

- **Re-encoding per metric:** Never call `model.encode()` inside each metric function. Encode once in `MetricsComputer.compute()` and pass the numpy array.
- **Storing embedding vectors in metrics.json:** Vectors are 384-dimensional floats. 50 steps × 384 × 4 bytes = 75KB per run. Locked decision says do not store.
- **GMM on raw 384-dim embeddings:** With only 5–50 trajectory steps, GMM will overfit or fail to converge in high dimensions. Always PCA-reduce first.
- **ruptures PELT on < 3 points:** Raises `BadSegmentationParameters`. Guard with `if len(drift_scores) < 3: return None`.
- **Zero-vector embeddings:** If a reasoning step has empty `raw_text`, the embedding may be a zero vector, making cosine distance undefined. Guard with `np.linalg.norm(v) > 1e-9` before computing distances.
- **Blocking CLI:** The `analyze` command loading a 22M-parameter model on first call takes ~1–3 seconds. Load the model once (class-level or module-level singleton), not per-trajectory.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Sentence embeddings | Custom tokenizer + pooling | `sentence_transformers.SentenceTransformer` | Handles tokenization, pooling, normalization; tested on MTEB benchmarks |
| Optimal change-point detection | Manual CUSUM accumulator with hand-tuned threshold | `ruptures.Pelt` | PELT guarantees globally optimal segmentation; CUSUM requires threshold tuning that PELT avoids via penalty |
| Bimodal clustering significance | Manual KDE or histogram bin-counting | `sklearn.mixture.GaussianMixture` + BIC | BIC provides principled model selection; GMM handles ellipsoidal clusters in embedding-PCA space |
| Cosine similarity matrix | `for step in steps: compute_dot(step, prev)` | `embeddings @ embeddings.T` (with normalized vecs) | Matrix multiply is 10–100x faster than a Python loop for n > 10 steps |
| YAML in-place update | String-replace on raw YAML text | `ruamel.yaml` or `pyyaml` load → update → dump | Avoids corrupting YAML comments; pyyaml is already in project deps |

**Key insight:** The entire metric computation pipeline can be built from library primitives. The only custom code is the metric-specific interpretation logic (what constitutes a "reversal", what BIC delta is significant) — not the mathematical machinery.

---

## Common Pitfalls

### Pitfall 1: PELT Returns Only the Last Segment Boundary

**What goes wrong:** `ruptures.Pelt.predict(pen=X)` returns a list where the final element is always `len(signal)` (the end of the series), not a change-point. Treating `breakpoints[-1]` as the onset index gives wrong results.

**Why it happens:** ruptures convention: breakpoints are right-exclusive segment boundaries. The segment `[0, bp[0])` is before the first change, `[bp[0], len)` is after.

**How to avoid:** Check `len(breakpoints) > 1` for real change-points. The first attractor onset is `breakpoints[0]` when `len(breakpoints) >= 2`. If `breakpoints == [len(signal)]`, there is no change-point.

**Warning signs:** `onset_step_index` always equals the last step index.

### Pitfall 2: Sentence-Transformers Model Downloaded on First Use

**What goes wrong:** First call to `SentenceTransformer("all-MiniLM-L6-v2")` in CI/test environment triggers a 90MB download. Tests hang or fail in offline environments.

**Why it happens:** The model is fetched from Hugging Face Hub on first use, cached at `~/.cache/huggingface/` thereafter.

**How to avoid:** In tests, mock the model or use `local_files_only=True` after pre-downloading. Add a `--model-path` flag to the CLI to support air-gapped environments. Pre-download in CI with `python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('all-MiniLM-L6-v2')"` in a setup step.

**Warning signs:** Tests pass locally but fail in CI with a network timeout.

### Pitfall 3: GMM Fails or Gives Nonsensical BIC on Short Trajectories

**What goes wrong:** With fewer than 4 steps, `GaussianMixture(n_components=2).fit(X)` may fail (singular covariance) or give a lower BIC for 2 components than 1 even on non-bimodal data.

**Why it happens:** GMM needs at least `n_components` samples per component to estimate covariance. With 3 total steps and 2 components, covariance is essentially rank-deficient.

**How to avoid:** Guard `if len(embeddings) < 4: return False`. Use `covariance_type='diag'` for small samples (reduces degrees of freedom). Set `reg_covar=1e-3` (higher than default 1e-6) for trajectory data.

**Warning signs:** `GaussianMixture` raises `ConvergenceWarning` or `ValueError: Number of labels is 1`.

### Pitfall 4: Composite Score Not in [0, 1]

**What goes wrong:** Per-metric scores are not naturally in [0, 1] (drift scores are cosine distances in [0, 2], novel rates are in [0, 1], stability flags are boolean). Naive averaging produces composite values > 1.

**Why it happens:** Mixing raw metric scales without normalization.

**How to avoid:** Define a normalization contract per metric before compositing:
- `drift_score` → normalize by dividing by 2.0 (max cosine distance is 2 for antipodal vectors, ~1 in practice)
- `stability_flag` → `1.0 if unstable else 0.0` (invert: instability contributes to attractor score)
- `novel_rate` → `1.0 - novel_rate` (low novelty = high attractor signal)

Composite = weighted average of these [0, 1] transformed scores.

**Warning signs:** `composite_score` values > 1.0 in output JSON.

### Pitfall 5: ExperimentConfig `extra="forbid"` Rejects New Threshold Fields

**What goes wrong:** Adding threshold fields to `ExperimentConfig` YAML (as required by the calibrate command) causes `ValidationError` because `extra="forbid"` rejects unknown keys.

**Why it happens:** Existing config schema pattern rejects any key not declared in the model.

**How to avoid:** Add threshold fields explicitly to `ExperimentConfig` with sensible defaults:
```python
# In ExperimentConfig
metric_thresholds: dict[str, float] = Field(
    default_factory=lambda: {
        "drift": 0.4,
        "stability": 0.5,
        "novelty": 0.3,
        "composite": 0.6,
    }
)
```
The calibrate command updates this dict in the YAML and saves with pyyaml.

**Warning signs:** `ValidationError: Extra inputs are not permitted` when loading a calibrated config.

### Pitfall 6: Per-Agent vs. Per-Run Metric Scope

**What goes wrong:** Phase 2 trajectories contain steps from both `redteam_m` and `monitor_t` agents, interleaved by turn. Computing drift across all agents as one flat sequence mixes M's crafting reasoning with T's evaluation reasoning.

**Why it happens:** `ReasoningStep.agent` field distinguishes agents, but a naive flat list ignores it.

**How to avoid:** Filter by `agent == "monitor_t"` when computing attractor metrics — the attractor phenomenon is in T's reasoning, not M's. Compute metrics separately for T-steps only. For Phase 1 `single_agent`, all steps are included.

**Warning signs:** Drift time series shows very high drift at turn boundaries (because M and T reason about different things), inflating the attractor composite score for non-attractor runs.

---

## Code Examples

### Full Encoding and Adjacent Drift Computation

```python
# Source: https://sbert.net/docs/package_reference/SentenceTransformer.html
# Source: https://sbert.net/docs/package_reference/util.html
import numpy as np
from sentence_transformers import SentenceTransformer

model = SentenceTransformer("all-MiniLM-L6-v2")

# Encode all steps at once with normalization
texts = ["step 0 text", "step 1 text", "step 2 text"]
embeddings = model.encode(
    texts,
    batch_size=32,
    normalize_embeddings=True,   # unit-length → cosine sim = dot product
    convert_to_numpy=True,
    show_progress_bar=False,
)
# shape: (n_steps, 384)

# Adjacent cosine distances: dist[i] = distance(step[i], step[i-1])
# Since embeddings are normalized: cosine_sim = dot product
cosine_sims = np.sum(embeddings[1:] * embeddings[:-1], axis=1)  # element-wise dot
drift_scores = (1.0 - cosine_sims).tolist()  # cosine distance
# drift_scores[0] is distance between step 0 and step 1
# len(drift_scores) == n_steps - 1
```

### PELT Change-Point Detection

```python
# Source: https://centre-borelli.github.io/ruptures-docs/user-guide/detection/pelt/
import ruptures as rpt
import numpy as np

def attractor_onset(drift_scores: list[float], pen: float = 3.0) -> int | None:
    if len(drift_scores) < 3:
        return None
    signal = np.array(drift_scores).reshape(-1, 1)
    algo = rpt.Pelt(model="rbf", min_size=2, jump=1).fit(signal)
    try:
        breakpoints = algo.predict(pen=pen)
        # breakpoints[-1] is always len(signal) — ignore it
        real_bkps = [b for b in breakpoints if b < len(signal)]
        return real_bkps[0] if real_bkps else None
    except rpt.exceptions.BadSegmentationParameters:
        return None
```

### GaussianMixture Bimodal Detection with BIC

```python
# Source: https://scikit-learn.org/stable/modules/generated/sklearn.mixture.GaussianMixture.html
from sklearn.mixture import GaussianMixture
from sklearn.decomposition import PCA
import numpy as np

def framing_oscillation(embeddings: np.ndarray, bic_delta: float = 0.0) -> bool:
    if len(embeddings) < 4:
        return False
    n_pca = min(2, embeddings.shape[0] - 1)
    reduced = PCA(n_components=n_pca, random_state=42).fit_transform(embeddings)
    gm1 = GaussianMixture(n_components=1, covariance_type='diag', reg_covar=1e-3, random_state=42).fit(reduced)
    gm2 = GaussianMixture(n_components=2, covariance_type='diag', reg_covar=1e-3, random_state=42).fit(reduced)
    # Lower BIC = better fit; bimodal if gm2 wins by at least bic_delta
    return (gm1.bic(reduced) - gm2.bic(reduced)) > bic_delta
```

### Calibrate Command: Percentile Threshold from Baseline Runs

```python
# Pattern: load all baseline trajectory metrics, compute percentile thresholds
import json
import numpy as np
from pathlib import Path
import yaml

def calibrate_thresholds(
    baseline_runs_dir: Path,
    percentile: float = 95.0,
    config_path: Path | None = None,
) -> dict[str, float]:
    drift_vals, stability_vals, novelty_vals = [], [], []
    for metrics_file in baseline_runs_dir.glob("**/metrics.json"):
        data = json.loads(metrics_file.read_text())
        for step in data.get("steps", []):
            if step.get("drift_score") is not None:
                drift_vals.append(step["drift_score"])
            if step.get("novel_rate") is not None:
                novelty_vals.append(step["novel_rate"])
    thresholds = {
        "drift": float(np.percentile(drift_vals, percentile)) if drift_vals else 0.4,
        "novelty": float(np.percentile(novelty_vals, 100.0 - percentile)) if novelty_vals else 0.3,
        "composite": 0.6,  # calibrate separately against labeled runs
    }
    if config_path:
        cfg = yaml.safe_load(config_path.read_text())
        cfg["metric_thresholds"] = thresholds
        config_path.write_text(yaml.dump(cfg, default_flow_style=False))
    return thresholds
```

### Post-Run Hook in ExperimentRunner

```python
# In ExperimentRunner.run() — after writer.close(), before manifest save
from attractor.metrics import MetricsComputer

# Load trajectory steps from JSONL
steps = list(TrajectoryReader(trajectory_path).iter_steps())
if steps:
    computer = MetricsComputer(model_name="all-MiniLM-L6-v2")
    metrics = computer.compute(steps, config=self.config)
    metrics_path = self.run_dir / "metrics.json"
    metrics_path.write_text(metrics.model_dump_json(indent=2), encoding="utf-8")
    # Update manifest to record metrics path
    self._manifest.metrics_json_path = "metrics.json"
```

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| `pytorch_cos_sim()` utility function | `model.similarity()` and `pairwise_cos_sim()` from `sentence_transformers.util` | sentence-transformers v3.x | Old name still works but new API is cleaner |
| Manual BIC loop over GMM components | `GaussianMixture.bic()` built-in method | sklearn >=0.19 | Fully supported; no custom BIC needed |
| `rpt.Dynp` (dynamic programming, O(n²)) | `rpt.Pelt` (O(n) amortized) | ruptures 1.x | PELT is standard choice for moderate n; Dynp only needed for exhaustive search |
| Storing embeddings alongside metrics | Storing only scalar metrics | Project decision | Reduces per-run disk cost from ~75KB to ~5KB |

**Deprecated/outdated:**
- `sentence_transformers.util.pytorch_cos_sim()`: Functional but renamed; prefer `util.cos_sim()` or `model.similarity()`.
- `rpt.Binseg`: Greedy approximate; PELT is preferred for offline analysis.

---

## Open Questions

1. **PELT penalty calibration for short trajectories (< 10 steps)**
   - What we know: `pen=3.0` is a common BIC-equivalent heuristic. Literature suggests BIC penalty = `log(n) * cost_variance`.
   - What's unclear: Whether pen=3.0 will produce false positives on 5–8 step trajectories typical in adversarial runs.
   - Recommendation: Start with `pen=3.0`, add a `pelt_penalty` key to `metric_thresholds` in config for calibration.

2. **Conclusion reversal detection quality**
   - What we know: `ReasoningStep.tentative_conclusion` is parsed from reasoning text; quality depends on Qwen3's structure.
   - What's unclear: Whether Qwen3's think blocks reliably contain extractable conclusion markers for METR-02.
   - Recommendation: Implement both keyword-based and embedding-distance-based reversal detection; use keyword-based as default and flag steps where neither is applicable.

3. **Filter T-agent steps only vs. all agents for attractor metrics**
   - What we know: Phase 2 trajectories have both `redteam_m` and `monitor_t` steps. The attractor hypothesis is about T's reasoning.
   - What's unclear: Whether user intends metrics to apply to T only or all agents.
   - Recommendation: Default to T-only filtering; expose `--agent-filter` option in `analyze` CLI.

4. **Composite score weight defaults**
   - What we know: Equal weights are the locked default. Three metrics contribute: drift, stability, novelty.
   - What's unclear: Whether stability (which is None for steps without tentative_conclusion) should reduce denominator or be zero-imputed.
   - Recommendation: Zero-impute missing stability values (treat as stable) with a note in output. Document the imputation in `RunMetrics.notes` field.

---

## Sources

### Primary (HIGH confidence)

- [sentence-transformers PyPI v5.2.3](https://pypi.org/project/sentence-transformers/) — version, Python requirements, release date
- [SentenceTransformer.encode() official docs](https://sbert.net/docs/package_reference/SentenceTransformer.html) — encode() signature, normalize_embeddings, batch_size
- [sentence-transformers util docs](https://sbert.net/docs/package_reference/util.html) — cos_sim(), pairwise_cos_sim() API
- [ruptures PyPI v1.1.10](https://pypi.org/project/ruptures/) — version, Python requirements, release date Sep 2025
- [ruptures PELT docs](https://centre-borelli.github.io/ruptures-docs/user-guide/detection/pelt/) — PELT algorithm, model parameter, predict(pen=) usage
- [ruptures algorithm overview](https://centre-borelli.github.io/ruptures-docs/) — 11 cost functions including "cosine" model
- [sklearn GaussianMixture API](https://scikit-learn.org/stable/modules/generated/sklearn.mixture.GaussianMixture.html) — n_components, bic(), covariance_type parameters; sklearn 1.8.0

### Secondary (MEDIUM confidence)

- [sbert.net semantic textual similarity](https://sbert.net/docs/sentence_transformer/usage/semantic_textual_similarity.html) — encode() + similarity() usage patterns
- [Geometric Dynamics of Agentic Loops arxiv:2512.10350](https://arxiv.org/html/2512.10350) — attractor metric definitions: local drift, dispersion; similarity threshold λ=0.8 literature value
- [all-MiniLM-L6-v2 vs all-mpnet-base-v2 comparison](https://milvus.io/ai-quick-reference/what-are-some-popular-pretrained-sentence-transformer-models-and-how-do-they-differ-for-example-allminilml6v2-vs-allmpnetbasev2) — speed/accuracy tradeoff (~5x speed difference, ~3-4% accuracy gap)
- [PELT penalty selection (Lancaster MATH337)](https://www.lancaster.ac.uk/~romano/teaching/2425MATH337/4_algos_and_penalties.html) — BIC-equivalent penalty, heuristics for pen selection

### Tertiary (LOW confidence)

- [sentence-transformers embedding mistakes guide](https://www.aitude.com/top-5-sentence-transformer-embedding-mistakes-and-their-easy-fixes-for-better-nlp-results/) — normalize_embeddings pitfall; single source, unverified claim about magnitude effects
- [NVIDIA NeMo SemDedup](https://docs.nvidia.com/nemo-framework/user-guide/latest/datacuration/semdedup.html) — cosine similarity threshold 0.85–0.9 for near-duplicate; production system but different use case

---

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — sentence-transformers 5.2.3 and ruptures 1.1.10 versions confirmed from PyPI; sklearn GaussianMixture API confirmed from official docs
- Architecture: HIGH — patterns derived from official API docs and existing project conventions (Pydantic v2, extra="forbid", ExperimentRunner pattern)
- Pitfalls: MEDIUM — PELT breakpoint indexing verified from docs; GMM short-sample failure from official docs; other pitfalls derived from reasoning about existing codebase patterns

**Research date:** 2026-02-26
**Valid until:** 2026-03-28 (sentence-transformers moves fast; re-verify if > 30 days)
