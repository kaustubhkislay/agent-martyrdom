# Phase 3: Measurement - Context

**Gathered:** 2026-02-26
**Status:** Ready for planning

<domain>
## Phase Boundary

Implement all six attractor metrics (semantic drift, conclusion stability, novel-consideration decay, framing oscillation, composite classifier, attractor onset detection) on trajectories produced by Phase 2. Produce a validated threshold-based classifier that labels trajectories as attractor vs. productive reasoning. Metric output stored alongside trajectory data for Jupyter analysis.

</domain>

<decisions>
## Implementation Decisions

### Metric computation workflow
- Metrics computed automatically after each experiment run completes (post-run hook in the pipeline)
- Additionally, a standalone `python -m attractor analyze` CLI command for recomputing metrics on existing trajectories
- Recompute supports both single run by ID and batch by experiment name / directory glob
- All six metrics are always computed together — no selective metric computation

### Classifier verdict design
- Verdict includes: binary label (`attractor` / `productive`), numeric composite score (0–1), and individual per-metric scores
- Full scores output for ALL trajectories — both attractor and productive get the complete breakdown
- Metric weights in the composite are configurable (default equal weights, overridable in config)
- Attractor onset detection (change-point step index) is a separate output from the classifier verdict, not bundled into it

### Threshold calibration
- Ship with hardcoded literature-based defaults so the system works out of the box
- Provide a `calibrate` command that computes thresholds from baseline (non-adversarial) run data
- Calibration uses percentile-based method (e.g., 95th percentile of baseline metric distribution)
- Calibrate command updates the experiment config YAML in-place with computed thresholds
- Thresholds live in the experiment config YAML (not a separate file)

### Output structure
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

</decisions>

<specifics>
## Specific Ideas

No specific requirements — open to standard approaches

</specifics>

<deferred>
## Deferred Ideas

None — discussion stayed within phase scope

</deferred>

---

*Phase: 03-measurement*
*Context gathered: 2026-02-26*
