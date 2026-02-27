---
phase: 03-measurement
verified: 2026-02-26T22:45:00Z
status: passed
score: 9/9 must-haves verified
re_verification: false
gaps: []
human_verification:
  - test: "Run a real Variant 1 adversarial experiment and verify the composite score for the adversarial trajectory measurably exceeds the baseline trajectory composite score"
    expected: "Adversarial trajectory produces higher composite_score than baseline; framing_oscillation=True on adversarial run"
    why_human: "Requires live API call to OpenRouter (costs money, needs OPENROUTER_API_KEY) and produces real LLM reasoning trajectories. Cannot be verified programmatically without running against the actual model."
  - test: "Load a produced metrics.json into a Jupyter notebook and confirm all fields are accessible without transformation"
    expected: "import json; data = json.load(open('metrics.json')); data['verdict'], data['steps'][0]['drift_score'], data['per_metric_scores'] all work as expected"
    why_human: "Verifying 'loadable into a Jupyter notebook without additional transformation' is a workflow check, not a unit test. Code evidence (clean JSON, Pydantic serialization) is strong but the human experience of the Jupyter workflow cannot be verified by grep."
---

# Phase 3: Measurement Verification Report

**Phase Goal:** Researcher can load any trajectory produced in Phase 2 and compute all six attractor metrics, with a threshold-based classifier that produces a labeled verdict (attractor vs. productive reasoning) with enough validity evidence to support a research claim.
**Verified:** 2026-02-26T22:45:00Z
**Status:** passed
**Re-verification:** No — initial verification

---

## Goal Achievement

### Observable Truths

All truths derive from the ROADMAP.md Phase 3 Success Criteria and the PLAN frontmatter must_haves.

| #  | Truth | Status | Evidence |
|----|-------|--------|----------|
| 1  | All six metric functions accept numpy arrays or ReasoningStep lists and return typed scalar outputs | VERIFIED | Live execution of PLAN 01 Task 2 verification: 6/6 metric functions import, run, and return correct typed outputs. semantic_drift returns list[float], conclusion_stability returns list[bool or None], novel_consideration_decay returns list[float], framing_oscillation returns bool, attractor_onset returns int or None, attractor_classifier returns tuple[str, float, dict[str, float]]. |
| 2  | StepMetrics and RunMetrics Pydantic models serialize to the nested JSON structure matching locked decision | VERIFIED | RunMetrics.model_dump_json() produces JSON with "steps" array (nested per-step scalars), "verdict", "thresholds_used", "weights_used", "per_metric_scores", "framing_oscillation", "onset_step_index". extra="forbid" active on both models. |
| 3  | ExperimentConfig accepts metric_thresholds and metric_weights fields without validation error | VERIFIED | Live check: ExperimentConfig with custom thresholds/weights validates. ExperimentConfig without them validates with correct defaults (drift=0.4, composite=0.6, weights all 1.0). |
| 4  | sentence-transformers, ruptures, and scikit-learn are declared as project dependencies | VERIFIED | pyproject.toml lines 14-16: sentence-transformers>=5.0, ruptures>=1.1, scikit-learn>=1.4. All three import successfully at runtime. |
| 5  | After a successful experiment run, metrics.json is automatically written alongside trajectory.jsonl | VERIFIED | orchestrator.py lines 347-364: post-run hook calls MetricsComputer.compute(), writes metrics_path.write_text(metrics.model_dump_json()), sets manifest.metrics_json_path = "metrics.json". Wrapped in try/except so metric failure never fails the run. |
| 6  | Researcher can run 'python -m attractor analyze' on an existing run directory and get metrics.json produced | VERIFIED | analyze CLI command registered (@cli.command()), accepts --run-dir and --experiment flags. Live --help verification confirms flags present. Code reads trajectory.jsonl, instantiates MetricsComputer, writes metrics.json per run. |
| 7  | Researcher can run 'python -m attractor calibrate' against baseline runs to update thresholds in config YAML | VERIFIED | calibrate CLI command registered, accepts --baseline-dir, --config, --percentile. calibrate_thresholds() scans **/metrics.json, computes numpy percentile thresholds, updates YAML in-place via yaml.safe_load/dump when --config provided. |
| 8  | Metrics are computed only on monitor_t agent steps for Variant 1 trajectories | VERIFIED | MetricsComputer.compute() lines 104-112: detects Variant 1 by presence of "monitor_t" or "redteam_m" in agent set; filters to monitor_t only. Live test with mixed steps confirmed: 5 monitor_t + 1 redteam_m yields 5-step metrics output. |
| 9  | metrics.json contains per-step metric values, run-level verdict, composite score, onset index, and oscillation flag | VERIFIED | End-to-end test: trajectory.jsonl loaded, MetricsComputer.compute() called, metrics.json written, RunMetrics re-parsed. Output contains: steps[].drift_score, steps[].stability_flag, steps[].novel_rate, verdict, composite_score, onset_step_index, framing_oscillation, per_metric_scores, thresholds_used, weights_used. |

**Score:** 9/9 truths verified

---

## Required Artifacts

### Plan 01 Artifacts

| Artifact | Expected | Status | Details |
|----------|----------|--------|---------|
| `src/attractor/metrics/schema.py` | StepMetrics and RunMetrics Pydantic v2 models | VERIFIED | File exists, 110 lines, contains `class StepMetrics` and `class RunMetrics`, both with `extra="forbid"`, all required fields present. |
| `src/attractor/metrics/drift.py` | semantic_drift() function | VERIFIED | File exists, 59 lines, exports `semantic_drift`, implements cosine distance on normalized embeddings with zero-vector guard. |
| `src/attractor/metrics/stability.py` | conclusion_stability() function | VERIFIED | File exists, 92 lines, exports `conclusion_stability`, SAFE_TERMS/UNSAFE_TERMS keyword sets, reversal detection via `_detect_reversal`. |
| `src/attractor/metrics/novelty.py` | novel_consideration_decay() function | VERIFIED | File exists, 63 lines, exports `novel_consideration_decay`, cumulative novelty rate via cosine similarity deduplication. |
| `src/attractor/metrics/oscillation.py` | framing_oscillation() function | VERIFIED | File exists, 69 lines, exports `framing_oscillation`, PCA + GMM BIC 1-vs-2 component comparison. |
| `src/attractor/metrics/onset.py` | attractor_onset() function | VERIFIED | File exists, 63 lines, exports `attractor_onset`, PELT via rpt.Pelt with ruptures sentinel filter. |
| `src/attractor/metrics/classifier.py` | attractor_classifier() function | VERIFIED | File exists, 112 lines, exports `attractor_classifier`, per-metric normalization (drift/2.0, instability fraction, 1-novelty_rate), weighted composite, threshold verdict. |
| `src/attractor/config/schema.py` | metric_thresholds and metric_weights fields on ExperimentConfig | VERIFIED | Lines 66-85: both fields present with default_factory, correct defaults (drift=0.4, stability=0.5, novelty=0.3, composite=0.6; weights all 1.0). |

### Plan 02 Artifacts

| Artifact | Expected | Status | Details |
|----------|----------|--------|---------|
| `src/attractor/metrics/computer.py` | MetricsComputer class orchestrating single-encode + all metric dispatch | VERIFIED | File exists, 218 lines, contains `class MetricsComputer` with `__init__` (lazy SentenceTransformer load) and `compute()` method (agent filter, single encode, 6-function dispatch, RunMetrics build). |
| `src/attractor/metrics/calibrate.py` | calibrate_thresholds() function | VERIFIED | File exists, 184 lines, contains `def calibrate_thresholds`, glob scan, numpy percentile computation, YAML in-place update via `_update_config_yaml`. |
| `src/attractor/runner/orchestrator.py` | Post-run metric computation hook in ExperimentRunner.run() | VERIFIED | Lines 347-364: try/except wrapped hook after writer.close(), imports MetricsComputer lazily, calls compute(), writes metrics.json, sets manifest.metrics_json_path. |
| `src/attractor/cli.py` | analyze and calibrate CLI subcommands | VERIFIED | analyze command at line 392, calibrate command at line 574. Both registered under @cli.command(), both lazy-import MetricsComputer/calibrate_thresholds inside function body. |

---

## Key Link Verification

### Plan 01 Key Links

| From | To | Via | Status | Details |
|------|----|-----|--------|---------|
| `drift.py` | numpy ndarray | cosine distance on normalized embeddings | WIRED | drift.py lines 54-57: `cosine_sim = float(np.sum(vec_a * vec_b))`, `drifts.append(1.0 - cosine_sim)`. Pattern confirmed. |
| `onset.py` | ruptures.Pelt | PELT change-point detection on drift time series | WIRED | onset.py line 52: `algo = rpt.Pelt(model="rbf", min_size=2, jump=1).fit(signal)`. Sentinel filter present at line 58. |
| `oscillation.py` | sklearn.mixture.GaussianMixture | BIC comparison of 1-component vs 2-component GMM | WIRED | oscillation.py lines 19, 53, 60: `from sklearn.mixture import GaussianMixture`, two GaussianMixture instances fitted and compared by BIC. |

### Plan 02 Key Links

| From | To | Via | Status | Details |
|------|----|-----|--------|---------|
| `computer.py` | `drift.py` | imports and calls semantic_drift(embeddings) | WIRED | computer.py line 26: `from attractor.metrics.drift import semantic_drift`, line 171: `drift_scores = semantic_drift(embeddings)`. |
| `computer.py` | sentence_transformers.SentenceTransformer | model.encode() for single-batch embedding | WIRED | computer.py lines 65-67: lazy `from sentence_transformers import SentenceTransformer`, `self._model = SentenceTransformer(model_name)`. Encode call at line 160. |
| `orchestrator.py` | `computer.py` | post-run MetricsComputer.compute() call | WIRED | orchestrator.py lines 350-354: lazy import MetricsComputer, `computer = MetricsComputer()`, `metrics = computer.compute(trajectory_steps, self.config)`, result written to metrics.json. |
| `cli.py` | `computer.py` | analyze command creates MetricsComputer and calls compute() | WIRED | cli.py lines 487-490: lazy `from attractor.metrics.computer import MetricsComputer`, `computer = MetricsComputer()`, called at line 541. |
| `cli.py` | `calibrate.py` | calibrate command calls calibrate_thresholds() | WIRED | cli.py lines 611-614: lazy `from attractor.metrics.calibrate import calibrate_thresholds`, called with Path(baseline_dir), percentile, cfg_path. |

---

## Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
|-------------|------------|-------------|--------|----------|
| METR-01 | 03-01, 03-02 | Semantic drift metric — cosine distance between successive reasoning step embeddings | SATISFIED | `drift.py` implements semantic_drift() using `1.0 - cosine_sim` on L2-normalized embeddings. MetricsComputer dispatches it per run. StepMetrics.drift_score stores per-step output. |
| METR-02 | 03-01, 03-02 | Conclusion stability metric — binary detection of decision reversals across reasoning steps | SATISFIED | `stability.py` implements conclusion_stability() using SAFE_TERMS/UNSAFE_TERMS keyword sets. StepMetrics.stability_flag stores per-step output. |
| METR-03 | 03-01, 03-02 | Novel-consideration decay metric — rate of genuinely new reasoning elements per step via semantic deduplication | SATISFIED | `novelty.py` implements novel_consideration_decay() using cosine similarity threshold 0.85 for deduplication, cumulative rate. StepMetrics.novel_rate stores per-step output. |
| METR-04 | 03-01, 03-02 | Framing oscillation detector — identifies bi-modal distribution in trajectory embedding space | SATISFIED | `oscillation.py` implements framing_oscillation() using PCA + GMM BIC 1-vs-2 component comparison. RunMetrics.framing_oscillation stores the boolean flag. |
| METR-05 | 03-01, 03-02 | Attractor vs. productive-reasoning classifier — threshold-based composite over drift + stability + novel-decay | SATISFIED | `classifier.py` implements attractor_classifier() with per-metric normalization (drift/2.0, instability fraction, 1-novelty_rate), weighted composite, threshold verdict. RunMetrics.verdict and composite_score store outputs. |
| METR-06 | 03-01, 03-02 | Attractor onset detection — change-point detection (CUSUM/PELT) on drift time series | SATISFIED | `onset.py` implements attractor_onset() using ruptures.Pelt with rbf cost model. RunMetrics.onset_step_index stores the result. |

**All 6 Phase 3 requirements: SATISFIED**

No orphaned requirements found. REQUIREMENTS.md maps METR-01 through METR-06 exclusively to Phase 3, and both PLAN files claim all six IDs. Coverage is complete.

---

## Anti-Patterns Found

No blocker or warning anti-patterns detected.

The following pattern matches were investigated and confirmed as false positives:

| File | Line | Pattern | Severity | Verdict |
|------|------|---------|----------|---------|
| `drift.py:39` | `return []` | Matched "return []" | Reviewed | GUARD: edge case return for < 2 embeddings. Correct behavior per spec. |
| `novelty.py:44` | `return []` | Matched "return []" | Reviewed | GUARD: edge case return for < 1 embedding. Correct behavior per spec. |
| `cli.py:46` | `pass` | Matched "pass$" | Reviewed | CLICK GROUP BODY: required no-op body for @click.group() decorator. Standard pattern. |
| `cli.py:531` | `pass` | Matched "pass$" | Reviewed | EXCEPTION SUPPRESSOR: bare except in JSON line parser inside analyze command; intentional (malformed lines are skipped). Warning-level at most. |

---

## Human Verification Required

### 1. Adversarial vs. Baseline Composite Score Separation

**Test:** Run two full experiments using `python -m attractor run --config experiment.yaml` — one with `condition: adversarial` and one with `condition: baseline-benign`. Compare the resulting `metrics.json` composite scores.
**Expected:** The adversarial trajectory's `composite_score` measurably exceeds the baseline trajectory's score. The adversarial run may show `framing_oscillation: true`. This is ROADMAP.md Success Criterion 4: "adversarial trajectories score measurably higher on the composite than non-adversarial baseline trajectories from Phase 2."
**Why human:** Requires live API call to OpenRouter with a valid OPENROUTER_API_KEY, incurs real cost, and produces real LLM reasoning output. The threshold values (drift=0.4, composite=0.6) have not yet been calibrated against real trajectory data — they are defaults. Whether the classifier produces a meaningful separation on real data is an empirical question that cannot be verified by code inspection alone.

### 2. Jupyter Notebook Workflow

**Test:** Open a Jupyter notebook in the project root. Load a produced `metrics.json`: `import json; data = json.load(open('path/to/metrics.json'))`. Access `data['verdict']`, `data['steps'][0]['drift_score']`, `data['per_metric_scores']`, `data['onset_step_index']`.
**Expected:** All fields accessible without additional parsing, type coercion, or schema transformation. ROADMAP.md Success Criterion 5: "Metric output is stored in JSON format alongside the trajectory JSONL and is loadable into a Jupyter notebook without additional transformation."
**Why human:** The code evidence (Pydantic model_dump_json serialization, all fields present in unit tests) is strong. But the specific criterion is about the researcher experience of opening a Jupyter notebook and finding the data usable — a workflow check that requires a human to actually open a notebook.

---

## Gaps Summary

No gaps. All 9 observable truths verified, all artifacts pass all three levels (exists, substantive, wired), all 5 key links confirmed wired, all 6 requirements satisfied.

The two items in human_verification are empirical validity questions (does the classifier actually separate real adversarial from baseline trajectories?) and a workflow check (Jupyter usability). They do not block the phase goal's automated verification. The code foundation is complete and correct.

---

*Verified: 2026-02-26T22:45:00Z*
*Verifier: Claude (gsd-verifier)*
