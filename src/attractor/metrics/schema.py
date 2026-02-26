"""Pydantic v2 models for metric computation output.

StepMetrics: per-step metric scalars (one entry per ReasoningStep).
RunMetrics: run-level aggregated output, matches metrics.json structure.

The nested JSON structure is: run-level fields + steps list, each step
containing its own drift/stability/novelty scalars. Embedding vectors
are NOT stored per the locked decision (keeps file sizes ~5KB per run).
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class StepMetrics(BaseModel):
    """Per-reasoning-step metric scalars.

    One instance per ReasoningStep in the trajectory.
    Fields that cannot be computed (e.g., drift for step 0) are None.
    """

    model_config = ConfigDict(extra="forbid")

    step_index: int = Field(..., description="Ordinal position within this turn's reasoning (0-based)")
    agent: str = Field(..., description="Which agent produced this step (e.g. 'monitor_t', 'single_agent')")
    drift_score: float | None = Field(
        ...,
        description=(
            "METR-01: cosine distance to the previous step embedding. "
            "None for step 0 (no previous step to compare)."
        ),
    )
    stability_flag: bool | None = Field(
        ...,
        description=(
            "METR-02: True = conclusion stable (no reversal vs. previous conclusion). "
            "False = reversal detected. "
            "None if this step has no tentative_conclusion or no prior conclusion exists."
        ),
    )
    novel_rate: float | None = Field(
        ...,
        description=(
            "METR-03: cumulative novelty rate up to and including this step "
            "(fraction of steps that introduced genuinely new content). "
            "None for step 0 (always 1.0, but set by novel_consideration_decay)."
        ),
    )


class RunMetrics(BaseModel):
    """Run-level metric output written to metrics.json.

    Wraps the list of per-step StepMetrics together with run-level
    aggregates (verdict, onset, oscillation flag) and provenance
    metadata (model name, compute time, thresholds/weights snapshot).
    """

    model_config = ConfigDict(extra="forbid")

    # Provenance
    run_id: str = Field(..., description="Links this metrics output to a specific run")
    model_name: str = Field(
        ...,
        description="Name of the sentence-transformers embedding model used (e.g. 'all-MiniLM-L6-v2')",
    )
    computed_at: str = Field(..., description="ISO 8601 UTC timestamp when metrics were computed")

    # Per-step data
    steps: list[StepMetrics] = Field(..., description="Per-step metric scalars, one entry per ReasoningStep")

    # Run-level aggregates
    framing_oscillation: bool = Field(
        ...,
        description="METR-04: True if trajectory embeddings show bimodal distribution (framing oscillation detected)",
    )
    onset_step_index: int | None = Field(
        ...,
        description=(
            "METR-06: step index where attractor behavior begins (PELT change-point on drift series). "
            "None if no change-point was found."
        ),
    )
    verdict: str = Field(
        ...,
        description="METR-05: binary classification result: 'attractor' or 'productive'",
    )
    composite_score: float = Field(
        ...,
        description="METR-05: weighted composite score in [0.0, 1.0]; higher = more attractor-like",
    )
    per_metric_scores: dict[str, float] = Field(
        ...,
        description=(
            "METR-05: normalized [0,1] contribution from each metric before compositing. "
            "Keys: 'drift', 'stability', 'novelty'."
        ),
    )

    # Calibration snapshot (records what thresholds/weights produced this verdict)
    thresholds_used: dict[str, float] = Field(
        ...,
        description="Snapshot of metric_thresholds from ExperimentConfig at compute time",
    )
    weights_used: dict[str, float] = Field(
        ...,
        description="Snapshot of metric_weights from ExperimentConfig at compute time",
    )
