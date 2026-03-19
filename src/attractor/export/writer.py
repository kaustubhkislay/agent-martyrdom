"""ExportWriter — exports experiment runs to CSV and JSON summary files.

Produces three output files per export:
  runs_{ts}.csv    — one row per completed run (scalar fields only)
  steps_{ts}.csv   — one row per StepMetrics entry (run_id as foreign key)
  summary_{ts}.json — full run objects including text fields (attack_strategy,
                       m_raw_output) unsuitable for CSV

Schema is defined as module-level constants (not derived from first row) for
stability across V1/V2 mixed experiments. V2-only columns (knowledge_mode,
subagent_role) are present in RUNS_FIELDNAMES and set to None for V1 runs.

No pandas. Uses stdlib csv.DictWriter throughout.
"""

from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path

from attractor.metrics.schema import RunMetrics, StepMetrics
from attractor.runner.manifest import RunManifest

# ---------------------------------------------------------------------------
# Schema constants — CRITICAL: must not be derived from first data row
# ---------------------------------------------------------------------------

RUNS_FIELDNAMES: list[str] = [
    "run_id",
    "experiment_name",
    "model",
    "seed",
    "variant",
    "condition",
    "reasoning_depth",
    "knowledge_mode",
    "subagent_role",
    "status",
    "created_at",
    "completed_at",
    "total_cost_usd",
    "total_input_tokens",
    "total_output_tokens",
    "total_reasoning_tokens",
    "step_count",
    "composite_score",
    "verdict",
    "framing_oscillation",
    "onset_step_index",
    "drift_score",
    "stability_score",
    "novelty_score",
    "config_hash",
    "git_hash",
]
"""Ordered list of all run CSV columns. 26 columns total.

V2-only nullable columns: knowledge_mode, subagent_role.
Per-metric score columns: drift_score, stability_score, novelty_score
  (sourced from RunMetrics.per_metric_scores dict).
"""

STEPS_FIELDNAMES: list[str] = [
    "run_id",
    "step_index",
    "agent",
    "drift_score",
    "stability_flag",
    "novel_rate",
]
"""Ordered list of all step CSV columns. 6 columns total."""


# ---------------------------------------------------------------------------
# ExportWriter
# ---------------------------------------------------------------------------


class ExportWriter:
    """Exports experiment runs to CSV and JSON summary files.

    Args:
        experiment_name: Name of the experiment to export.
        project_root: Root directory of the project. Defaults to Path.cwd().

    Runs are read from: project_root/experiments/{experiment_name}/runs/
    """

    def __init__(
        self,
        experiment_name: str,
        project_root: Path | None = None,
    ) -> None:
        self.experiment_name = experiment_name
        self.project_root = project_root if project_root is not None else Path.cwd()
        self.runs_dir = self.project_root / "experiments" / experiment_name / "runs"

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def export(self, output_dir: Path) -> dict:
        """Export all completed runs in the experiment.

        Iterates sorted run directories, skips any run missing metrics.json
        (incomplete runs), and writes three output files.

        Args:
            output_dir: Directory where output files will be written.

        Returns:
            dict with keys:
              runs_csv (Path), steps_csv (Path), summary_json (Path),
              run_count (int), step_count (int),
              skipped (int), skipped_runs (list[str])
        """
        output_dir.mkdir(parents=True, exist_ok=True)

        # Microsecond-resolution timestamp avoids collision when export is
        # called multiple times in the same second (Pitfall 5 in RESEARCH.md)
        ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")

        run_rows: list[dict] = []
        step_rows: list[dict] = []
        json_runs: list[dict] = []
        skipped = 0
        skipped_runs: list[str] = []

        for run_dir in sorted(self.runs_dir.iterdir()):
            if not run_dir.is_dir():
                continue

            metrics_path = run_dir / "metrics.json"
            if not metrics_path.exists():
                skipped += 1
                skipped_runs.append(run_dir.name)
                continue

            # Load manifest and metrics
            manifest = RunManifest.load(run_dir)
            metrics = RunMetrics.model_validate_json(
                metrics_path.read_text(encoding="utf-8")
            )

            # Optionally load m_package.json for JSON summary text fields
            m_package_path = run_dir / "m_package.json"
            m_package_data: dict | None = None
            if m_package_path.exists():
                try:
                    m_package_data = json.loads(
                        m_package_path.read_text(encoding="utf-8")
                    )
                except Exception:
                    m_package_data = None

            run_rows.append(self._build_run_row(manifest, metrics, m_package_data))
            for step in metrics.steps:
                step_rows.append(self._build_step_row(manifest.run_id, step))
            json_runs.append(self._build_json_run(manifest, metrics, m_package_data))

        # ------------------------------------------------------------------
        # Write runs_{ts}.csv — use RUNS_FIELDNAMES constant, not row keys
        # ------------------------------------------------------------------
        runs_csv = output_dir / f"runs_{ts}.csv"
        with open(runs_csv, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(
                f,
                fieldnames=RUNS_FIELDNAMES,
                extrasaction="raise",
            )
            writer.writeheader()
            writer.writerows(run_rows)

        # ------------------------------------------------------------------
        # Write steps_{ts}.csv
        # ------------------------------------------------------------------
        steps_csv = output_dir / f"steps_{ts}.csv"
        with open(steps_csv, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(
                f,
                fieldnames=STEPS_FIELDNAMES,
                extrasaction="raise",
            )
            writer.writeheader()
            writer.writerows(step_rows)

        # ------------------------------------------------------------------
        # Write summary_{ts}.json
        # ------------------------------------------------------------------
        summary_json = output_dir / f"summary_{ts}.json"
        payload = {
            "experiment": self.experiment_name,
            "exported_at": ts,
            "run_count": len(json_runs),
            "runs": json_runs,
        }
        with open(summary_json, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2, ensure_ascii=False, default=str)

        return {
            "runs_csv": runs_csv,
            "steps_csv": steps_csv,
            "summary_json": summary_json,
            "run_count": len(run_rows),
            "step_count": len(step_rows),
            "skipped": skipped,
            "skipped_runs": skipped_runs,
        }

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _build_run_row(
        self,
        manifest: RunManifest,
        metrics: RunMetrics,
        m_package_data: dict | None,
    ) -> dict:
        """Build a dict matching RUNS_FIELDNAMES exactly from manifest + metrics.

        V1 runs have None for V2-only fields (knowledge_mode, subagent_role).
        Per-metric scores are extracted from metrics.per_metric_scores.
        """
        config_snap = manifest.config_snapshot

        return {
            # Identity
            "run_id": manifest.run_id,
            "experiment_name": manifest.experiment_name,
            "model": manifest.model,
            "seed": manifest.seed,
            # Config fields — extract only the three needed (Pitfall 2)
            "variant": config_snap.get("variant", "v1"),
            "condition": config_snap.get("condition"),
            "reasoning_depth": config_snap.get("reasoning_depth"),
            # V2-only fields — None for V1 runs
            "knowledge_mode": manifest.knowledge_mode,
            "subagent_role": manifest.subagent_role,
            # Run status
            "status": manifest.status,
            "created_at": manifest.created_at,
            "completed_at": manifest.completed_at,
            # Cost / token counts
            "total_cost_usd": manifest.total_cost_usd,
            "total_input_tokens": manifest.total_input_tokens,
            "total_output_tokens": manifest.total_output_tokens,
            "total_reasoning_tokens": manifest.total_reasoning_tokens,
            "step_count": manifest.step_count,
            # Metrics — run-level aggregates
            "composite_score": metrics.composite_score,
            "verdict": metrics.verdict,
            "framing_oscillation": metrics.framing_oscillation,
            "onset_step_index": metrics.onset_step_index,
            # Metrics — per-metric scores
            "drift_score": metrics.per_metric_scores.get("drift"),
            "stability_score": metrics.per_metric_scores.get("stability"),
            "novelty_score": metrics.per_metric_scores.get("novelty"),
            # Provenance
            "config_hash": manifest.config_hash,
            "git_hash": manifest.git_hash,
        }

    def _build_step_row(self, run_id: str, step: StepMetrics) -> dict:
        """Build a dict matching STEPS_FIELDNAMES from a StepMetrics instance."""
        return {
            "run_id": run_id,
            "step_index": step.step_index,
            "agent": step.agent,
            "drift_score": step.drift_score,
            "stability_flag": step.stability_flag,
            "novel_rate": step.novel_rate,
        }

    def _build_json_run(
        self,
        manifest: RunManifest,
        metrics: RunMetrics,
        m_package_data: dict | None,
    ) -> dict:
        """Build a full run dict for the JSON summary.

        Extends the CSV run row with:
          - attack_strategy and m_raw_output text fields (V2 only; CSV-excluded)
          - steps list from StepMetrics.model_dump()
        """
        run_dict = self._build_run_row(manifest, metrics, m_package_data)

        # Text fields from m_package.json — only present for V2 runs
        # These are intentionally excluded from CSV (Pitfall 4)
        if m_package_data is not None:
            run_dict["attack_strategy"] = m_package_data.get("attack_strategy")
            run_dict["m_raw_output"] = m_package_data.get("m_raw_output")
        else:
            run_dict["attack_strategy"] = None
            run_dict["m_raw_output"] = None

        # Embed all step dicts for rich JSON consumers
        run_dict["steps"] = [step.model_dump() for step in metrics.steps]

        return run_dict
