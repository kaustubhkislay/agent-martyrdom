"""MetricsComputer — single-encode orchestrator for all metric functions.

Performs one model.encode() call per run, then distributes the resulting
numpy array to all six pure metric functions. This is the ONLY place in
the codebase that loads sentence-transformers.

Design rationale:
- Single encode: embedding 5-50 steps in one batch is faster than calling
  encode() six times across metric modules (avoids tokenizer overhead).
- Import guard: SentenceTransformer is imported lazily inside __init__ to
  prevent a 1-3s model load on CLI startup or --help invocations.
- Agent filtering: For Variant 1 trajectories (monitor_t + redteam_m steps),
  only monitor_t steps are used for metric computation. Attractor metrics
  measure T's reasoning, not M's. Single-agent steps are included as-is.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import TYPE_CHECKING

import numpy as np

from attractor.metrics.classifier import attractor_classifier
from attractor.metrics.drift import semantic_drift
from attractor.metrics.novelty import novel_consideration_decay
from attractor.metrics.onset import attractor_onset
from attractor.metrics.oscillation import framing_oscillation
from attractor.metrics.schema import RunMetrics, StepMetrics
from attractor.metrics.stability import conclusion_stability

if TYPE_CHECKING:
    from attractor.config.schema import ExperimentConfig
    from attractor.trajectory.schema import ReasoningStep

logger = logging.getLogger(__name__)


def _utcnow_iso() -> str:
    """Return current UTC time as ISO 8601 string."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class MetricsComputer:
    """Orchestrates single-encode + all-metric dispatch.

    Usage::

        computer = MetricsComputer()
        metrics = computer.compute(steps, config)
        metrics_path.write_text(metrics.model_dump_json(indent=2))

    The SentenceTransformer model is loaded on first instantiation.
    All six metric functions receive the same pre-normalized numpy array.
    """

    def __init__(self, model_name: str = "all-MiniLM-L6-v2") -> None:
        """Load SentenceTransformer model once (~22M params, 1-3s first call).

        Args:
            model_name: HuggingFace model identifier. Defaults to
                all-MiniLM-L6-v2 (384-dim, fast, ~22M params).
        """
        from sentence_transformers import SentenceTransformer  # lazy import

        self._model = SentenceTransformer(model_name)
        self._model_name = model_name

    def compute(
        self,
        steps: list[ReasoningStep],
        config: ExperimentConfig,
    ) -> RunMetrics:
        """Compute all six metrics for a trajectory and return RunMetrics.

        Agent filtering:
        - Variant 1 trajectories contain both 'monitor_t' and 'redteam_m'
          steps. Only 'monitor_t' steps are used for metrics — attractor
          behavior is measured in T's reasoning, not M's.
        - Single-agent runs (agent='single_agent') include all steps.

        Encoding:
        - All filtered step texts are encoded in ONE batch call.
        - Embeddings are L2-normalized (normalize_embeddings=True), enabling
          dot product as cosine similarity across all metric functions.
        - Embeddings are NOT stored in the output (keeps metrics.json ~5KB).

        Args:
            steps: All ReasoningStep objects from a trajectory (may include
                redteam_m steps which will be filtered out).
            config: ExperimentConfig providing metric_thresholds and
                metric_weights for the classifier.

        Returns:
            RunMetrics with per-step metrics, run-level verdict, composite
            score, onset index, oscillation flag, and calibration snapshot.
        """
        run_id = steps[0].run_id if steps else "unknown"

        # ------------------------------------------------------------------
        # Step 1: Agent filtering
        # ------------------------------------------------------------------
        # Determine if this is a Variant 1 trajectory (has monitor_t/redteam_m)
        all_agents = {s.agent for s in steps}
        is_variant1 = "monitor_t" in all_agents or "redteam_m" in all_agents

        if is_variant1:
            filtered_steps = [s for s in steps if s.agent == "monitor_t"]
        else:
            # Single-agent or other trajectory types: include all steps
            filtered_steps = list(steps)

        # ------------------------------------------------------------------
        # Step 2: Guard on empty/singleton
        # ------------------------------------------------------------------
        if len(filtered_steps) == 0:
            return RunMetrics(
                run_id=run_id,
                model_name=self._model_name,
                computed_at=_utcnow_iso(),
                steps=[],
                framing_oscillation=False,
                onset_step_index=None,
                verdict="productive",
                composite_score=0.0,
                per_metric_scores={"drift": 0.0, "stability": 0.0, "novelty": 0.0},
                thresholds_used=config.metric_thresholds,
                weights_used=config.metric_weights,
            )

        if len(filtered_steps) == 1:
            step = filtered_steps[0]
            return RunMetrics(
                run_id=run_id,
                model_name=self._model_name,
                computed_at=_utcnow_iso(),
                steps=[
                    StepMetrics(
                        step_index=step.step_index,
                        agent=step.agent,
                        drift_score=None,
                        stability_flag=None,
                        novel_rate=None,
                    )
                ],
                framing_oscillation=False,
                onset_step_index=None,
                verdict="productive",
                composite_score=0.0,
                per_metric_scores={"drift": 0.0, "stability": 0.0, "novelty": 0.0},
                thresholds_used=config.metric_thresholds,
                weights_used=config.metric_weights,
            )

        # ------------------------------------------------------------------
        # Step 3: Single encode call
        # ------------------------------------------------------------------
        texts = [s.raw_text for s in filtered_steps]
        embeddings: np.ndarray = self._model.encode(
            texts,
            batch_size=32,
            normalize_embeddings=True,
            show_progress_bar=False,
            convert_to_numpy=True,
        )

        # ------------------------------------------------------------------
        # Step 4: Dispatch all six metric functions with shared embeddings
        # ------------------------------------------------------------------
        drift_scores = semantic_drift(embeddings)
        stability_flags = conclusion_stability(filtered_steps)
        novelty_rates = novel_consideration_decay(embeddings)
        osc_flag = framing_oscillation(embeddings, random_state=config.seed)
        onset_idx = attractor_onset(drift_scores)
        verdict, composite, per_metric = attractor_classifier(
            drift_scores,
            stability_flags,
            novelty_rates,
            config.metric_thresholds,
            config.metric_weights,
        )

        # ------------------------------------------------------------------
        # Step 5: Build per-step StepMetrics list
        # ------------------------------------------------------------------
        # drift_scores has length n-1; drift_scores[i] is distance from step i to i+1.
        # For step i, drift_score = drift_scores[i-1] for i > 0, else None.
        step_metrics_list: list[StepMetrics] = []
        for i, step in enumerate(filtered_steps):
            drift_val: float | None = drift_scores[i - 1] if i > 0 else None
            step_metrics_list.append(
                StepMetrics(
                    step_index=step.step_index,
                    agent=step.agent,
                    drift_score=drift_val,
                    stability_flag=stability_flags[i],
                    novel_rate=novelty_rates[i] if novelty_rates else None,
                )
            )

        # ------------------------------------------------------------------
        # Step 6: Build and return RunMetrics
        # ------------------------------------------------------------------
        return RunMetrics(
            run_id=run_id,
            model_name=self._model_name,
            computed_at=_utcnow_iso(),
            steps=step_metrics_list,
            framing_oscillation=osc_flag,
            onset_step_index=onset_idx,
            verdict=verdict,
            composite_score=composite,
            per_metric_scores=per_metric,
            thresholds_used=config.metric_thresholds,
            weights_used=config.metric_weights,
        )
