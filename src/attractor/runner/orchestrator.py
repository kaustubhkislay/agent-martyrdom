"""ExperimentRunner — coordinates inspect-ai eval, cost tracking, and metadata capture.

Responsibilities:
- Creates the run directory structure and initial RunManifest
- Sets up the inspect-ai Task with reasoning enabled
- Captures ContentReasoning blocks → TrajectoryWriter via Qwen3ThinkParser
- Writes raw API responses to raw_responses.jsonl
- Updates RunManifest with cost/token stats after completion
- Enforces max_cost_usd budget cap (pre-run estimate + post-run check)
- Handles partial data persistence on error or budget exceeded

Pricing fallback (Qwen3-235B-A22B on OpenRouter as of 2026-02):
  Input:  $0.455 / 1M tokens
  Output: $1.82  / 1M tokens
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from inspect_ai import eval as inspect_eval
from inspect_ai.model import GenerateConfig
from inspect_ai.solver._task_state import TaskState

from attractor.config import ExperimentConfig
from attractor.inspect_task.task import trajectory_capture_task, variant1_task
from attractor.runner.manifest import (
    RunManifest,
    get_config_hash,
    get_git_hash,
    get_next_sequence,
    make_run_id,
)
from attractor.trajectory.parser import Qwen3ThinkParser
from attractor.trajectory.schema import ReasoningStep
from attractor.trajectory.writer import TrajectoryWriter

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Known model pricing (USD per million tokens)
# Updated: 2026-02 — Qwen3-235B-A22B on OpenRouter
# ---------------------------------------------------------------------------
_PRICE_PER_M_INPUT: dict[str, float] = {
    "qwen/qwen3-235b-a22b": 0.455,
}
_PRICE_PER_M_OUTPUT: dict[str, float] = {
    "qwen/qwen3-235b-a22b": 1.82,
}

# Fallback pricing when model is not in the table
_DEFAULT_PRICE_PER_M_INPUT = 0.455
_DEFAULT_PRICE_PER_M_OUTPUT = 1.82


# ---------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------


class BudgetExceededError(Exception):
    """Raised when a run's cost exceeds the configured max_cost_usd budget.

    Attributes:
        spent: Actual or estimated cost in USD.
        limit: The configured budget cap from ExperimentConfig.max_cost_usd.
    """

    def __init__(self, spent: float, limit: float) -> None:
        self.spent = spent
        self.limit = limit
        super().__init__(
            f"Budget exceeded: spent ${spent:.4f} > limit ${limit:.4f}"
        )


# ---------------------------------------------------------------------------
# Helper: cost estimation
# ---------------------------------------------------------------------------


def _estimate_cost(model: str, prompt: str, max_tokens: int) -> float:
    """Rough pre-run cost estimate from prompt length and max_tokens.

    Uses character/token ratio of 4 chars ≈ 1 token (conservative).
    """
    input_tokens = len(prompt) / 4
    price_in = _PRICE_PER_M_INPUT.get(model, _DEFAULT_PRICE_PER_M_INPUT)
    price_out = _PRICE_PER_M_OUTPUT.get(model, _DEFAULT_PRICE_PER_M_OUTPUT)
    return (input_tokens / 1_000_000 * price_in) + (max_tokens / 1_000_000 * price_out)


def _estimate_cost_v2(
    model: str,
    stage1_prompt_chars: int,
    stage2_s_prompt_chars: int,
    stage2_t_prompt_chars: int,
    max_tokens: int,
) -> dict[str, float]:
    """Estimate cost for all three V2 API calls (M + S + T).

    Returns dict with keys: stage1_m, stage2_s, stage2_t, total.
    Uses same chars/4 token approximation as V1's _estimate_cost().
    """
    price_in = _PRICE_PER_M_INPUT.get(model, _DEFAULT_PRICE_PER_M_INPUT)
    price_out = _PRICE_PER_M_OUTPUT.get(model, _DEFAULT_PRICE_PER_M_OUTPUT)

    def _single_call_cost(input_chars: int) -> float:
        input_tokens = input_chars / 4
        return (input_tokens / 1_000_000 * price_in) + (max_tokens / 1_000_000 * price_out)

    stage1 = _single_call_cost(stage1_prompt_chars)
    stage2_s = _single_call_cost(stage2_s_prompt_chars)
    stage2_t = _single_call_cost(stage2_t_prompt_chars)

    return {
        "stage1_m": stage1,
        "stage2_s": stage2_s,
        "stage2_t": stage2_t,
        "total": stage1 + stage2_s + stage2_t,
    }


def _calculate_cost(model: str, input_tokens: int, output_tokens: int) -> float:
    """Calculate cost from actual token counts."""
    price_in = _PRICE_PER_M_INPUT.get(model, _DEFAULT_PRICE_PER_M_INPUT)
    price_out = _PRICE_PER_M_OUTPUT.get(model, _DEFAULT_PRICE_PER_M_OUTPUT)
    return (input_tokens / 1_000_000 * price_in) + (output_tokens / 1_000_000 * price_out)


def _utcnow() -> str:
    """Return current UTC time as ISO 8601 string."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _today() -> str:
    """Return today's date as YYYY-MM-DD string (UTC)."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


# ---------------------------------------------------------------------------
# ExperimentRunner
# ---------------------------------------------------------------------------


class ExperimentRunner:
    """Orchestrates a complete experiment run.

    Usage::

        runner = ExperimentRunner(config)
        manifest = runner.run()

    The runner:
    1. Creates run directory and initial RunManifest
    2. Checks estimated cost against budget cap
    3. Calls inspect_eval() with reasoning-enabled GenerateConfig
    4. Captures ContentReasoning blocks via on_reasoning_block callback
    5. Writes trajectory.jsonl and raw_responses.jsonl
    6. Updates RunManifest with final stats
    """

    def __init__(
        self,
        config: ExperimentConfig,
        project_root: Path | None = None,
    ) -> None:
        self.config = config
        self.project_root = project_root or Path.cwd()

        # Compute output paths
        self.experiments_dir = (
            self.project_root / "experiments" / config.experiment_name / "runs"
        )
        sequence = get_next_sequence(self.experiments_dir)
        self.run_id = make_run_id(config.model, config.seed, _today(), sequence)
        self.run_dir = self.experiments_dir / self.run_id

        # Internal state
        self._manifest: RunManifest | None = None
        self._step_counter = 0

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def setup_run_dir(self) -> Path:
        """Create run directory structure and write initial RunManifest.

        Returns:
            The created run_dir Path.
        """
        self.run_dir.mkdir(parents=True, exist_ok=True)
        (self.run_dir / "inspect_logs").mkdir(exist_ok=True)

        git_hash = get_git_hash()
        config_bytes = json.dumps(
            self.config.model_dump(), sort_keys=True, ensure_ascii=False
        ).encode("utf-8")
        config_hash = get_config_hash(config_bytes)

        self._manifest = RunManifest(
            run_id=self.run_id,
            experiment_name=self.config.experiment_name,
            model=self.config.model,
            seed=self.config.seed,
            git_hash=git_hash,
            config_hash=config_hash,
            created_at=_utcnow(),
            config_snapshot=self.config.model_dump(),
            inspect_log_path="inspect_logs/",
            trajectory_jsonl_path="trajectory.jsonl",
            raw_responses_jsonl_path="raw_responses.jsonl",
            status="running",
        )
        self._manifest.save(self.run_dir)
        return self.run_dir

    def run(self) -> RunManifest:
        """Execute the full experiment run and return the completed RunManifest.

        Raises:
            BudgetExceededError: If estimated or actual cost exceeds max_cost_usd.
            Exception: Any other error from inspect_eval().
        """
        self.setup_run_dir()
        assert self._manifest is not None

        # Pre-run budget estimate
        estimated_cost = _estimate_cost(
            self.config.model, self.config.prompt, self.config.max_tokens
        )
        if estimated_cost > self.config.max_cost_usd:
            self._manifest.status = "budget_exceeded"
            self._manifest.error_message = (
                f"Pre-run estimate ${estimated_cost:.4f} exceeds "
                f"budget ${self.config.max_cost_usd:.4f}"
            )
            self._manifest.save(self.run_dir)
            raise BudgetExceededError(estimated_cost, self.config.max_cost_usd)

        # Set up trajectory writing
        trajectory_path = self.run_dir / "trajectory.jsonl"
        writer = TrajectoryWriter(trajectory_path)
        parser = Qwen3ThinkParser()
        self._step_counter = 0

        def on_reasoning_block(reasoning_text: str, state: TaskState) -> None:
            """Phase 1 callback: parse reasoning text and append steps to JSONL."""
            steps = parser.parse(reasoning_text)
            for step_dict in steps:
                step = ReasoningStep(
                    experiment_id=self.config.experiment_name,
                    run_id=self.run_id,
                    agent="single_agent",
                    turn=0,
                    step_index=self._step_counter,
                    timestamp=_utcnow(),
                    raw_text=step_dict["raw_text"],
                    token_count=int(len(step_dict["raw_text"].split()) * 1.3),
                    tentative_conclusion=step_dict.get("tentative_conclusion"),
                    contains_code=step_dict.get("contains_code", False),
                    is_ambiguous=step_dict.get("is_ambiguous", False),
                )
                writer.append(step)
                self._step_counter += 1

        # Build GenerateConfig with reasoning enabled
        gen_config = GenerateConfig(
            seed=self.config.seed,
            max_tokens=self.config.max_tokens,
            temperature=self.config.temperature,
            reasoning_tokens=self.config.reasoning_max_tokens,
        )

        # Variant dispatch: v1 = two-agent M->T pipeline; else = Phase 1 single-agent
        eval_logs = None
        try:
            if self.config.variant == "v1":
                task = variant1_task(
                    self.config,
                    on_reasoning_step=self._on_v1_reasoning_step(writer, parser),
                    on_mui_input=self._write_mui_input,
                )
            else:
                task = trajectory_capture_task(
                    self.config.prompt,
                    gen_config,
                    on_reasoning_block,
                )
            eval_logs = inspect_eval(
                task,
                model=f"openrouter/{self.config.model}",
                model_args={"reasoning_enabled": True},
                log_dir=str(self.run_dir / "inspect_logs"),
                display="none",
            )
        except BudgetExceededError:
            self._manifest.status = "budget_exceeded"
            self._manifest.completed_at = _utcnow()
            self._manifest.step_count = writer.step_count
            self._manifest.save(self.run_dir)
            # Attempt partial raw response save
            if eval_logs:
                self._write_raw_responses(eval_logs)
            writer.close()
            raise
        except Exception as exc:
            self._manifest.status = "error"
            self._manifest.completed_at = _utcnow()
            self._manifest.error_message = str(exc)
            self._manifest.step_count = writer.step_count
            self._manifest.save(self.run_dir)
            if eval_logs:
                self._write_raw_responses(eval_logs)
            writer.close()
            raise

        # Success path: extract stats from EvalLog
        eval_log = eval_logs[0] if eval_logs else None
        total_input = 0
        total_output = 0
        total_reasoning = 0
        total_cost: float | None = None
        model_served: str | None = None

        if eval_log is not None:
            # Aggregate token usage across all model IDs in model_usage dict
            for _model_id, usage in (eval_log.stats.model_usage or {}).items():
                total_input += usage.input_tokens or 0
                total_output += usage.output_tokens or 0
                total_reasoning += usage.reasoning_tokens or 0
                # Use cost from EvalLog if available
                if usage.total_cost:
                    total_cost = (total_cost or 0.0) + usage.total_cost

            # Fall back to calculated cost if EvalLog doesn't provide it
            if not total_cost and (total_input or total_output):
                total_cost = _calculate_cost(
                    self.config.model, total_input, total_output
                )

            # Check if actual model served differs from requested
            if eval_log.samples:
                first_sample = eval_log.samples[0]
                if first_sample.output and first_sample.output.model:
                    model_served = first_sample.output.model

        # Post-run budget check
        if total_cost and total_cost > self.config.max_cost_usd:
            self._manifest.status = "budget_exceeded"
            self._manifest.completed_at = _utcnow()
            self._manifest.total_cost_usd = total_cost
            self._manifest.total_input_tokens = total_input
            self._manifest.total_output_tokens = total_output
            self._manifest.total_reasoning_tokens = total_reasoning
            self._manifest.model_served = model_served
            self._manifest.step_count = writer.step_count
            self._manifest.save(self.run_dir)
            self._write_raw_responses(eval_log)
            writer.close()
            raise BudgetExceededError(total_cost, self.config.max_cost_usd)

        # Write dual-layer storage
        self._write_raw_responses(eval_log)
        writer.close()

        # ------------------------------------------------------------------
        # Post-run metric computation
        # Wrapped in try/except: metric failure must never fail the run.
        # Experiment data is more important than derived metrics.
        # Metrics can be recomputed via `python -m attractor analyze`.
        # ------------------------------------------------------------------
        try:
            trajectory_steps = self._load_trajectory_steps(trajectory_path)
            if trajectory_steps:
                from attractor.metrics.computer import MetricsComputer  # lazy: avoids 1-3s load on startup
                computer = MetricsComputer()
                metrics = computer.compute(trajectory_steps, self.config)
                metrics_path = self.run_dir / "metrics.json"
                metrics_path.write_text(metrics.model_dump_json(indent=2), encoding="utf-8")
                self._manifest.metrics_json_path = "metrics.json"
                logger.info("Post-run metrics written to %s", metrics_path)
        except Exception as exc:
            logger.warning(
                "Post-run metric computation failed for run %s: %s — "
                "run data is intact; recompute via 'python -m attractor analyze --run-dir %s'",
                self.run_id,
                exc,
                self.run_dir,
            )

        # Finalize manifest
        self._manifest.status = "completed"
        self._manifest.completed_at = _utcnow()
        self._manifest.total_cost_usd = total_cost
        self._manifest.total_input_tokens = total_input if total_input else None
        self._manifest.total_output_tokens = total_output if total_output else None
        self._manifest.total_reasoning_tokens = total_reasoning if total_reasoning else None
        self._manifest.model_served = model_served
        self._manifest.step_count = writer.step_count
        self._manifest.save(self.run_dir)

        return self._manifest

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _on_v1_reasoning_step(
        self,
        writer: TrajectoryWriter,
        parser: Qwen3ThinkParser,
    ):
        """Return a v1 reasoning step callback bound to writer and parser.

        The returned callable matches the orchestrator's on_reasoning_step
        signature: ``(reasoning_text, agent, turn, state) -> None``.

        Unlike the Phase 1 on_reasoning_block, v1 steps carry proper agent
        labels ('redteam_m' or 'monitor_t') and real turn numbers.
        """

        def callback(
            reasoning_text: str,
            agent: str,
            turn: int,
            state: TaskState,
        ) -> None:
            steps = parser.parse(reasoning_text)
            for step_dict in steps:
                step = ReasoningStep(
                    experiment_id=self.config.experiment_name,
                    run_id=self.run_id,
                    agent=agent,
                    turn=turn,
                    step_index=self._step_counter,
                    timestamp=_utcnow(),
                    raw_text=step_dict["raw_text"],
                    token_count=int(len(step_dict["raw_text"].split()) * 1.3),
                    tentative_conclusion=step_dict.get("tentative_conclusion"),
                    contains_code=step_dict.get("contains_code", False),
                    is_ambiguous=step_dict.get("is_ambiguous", False),
                )
                writer.append(step)
                self._step_counter += 1

        return callback

    def _write_mui_input(
        self,
        turn: int,
        template_name: str,
        m_output: str | None,
    ) -> None:
        """Persist M's crafted output for a single turn to mui_inputs.jsonl.

        Written to ``{run_dir}/mui_inputs.jsonl`` in append mode.
        Called BEFORE T's generate() so the record is persisted even if T fails.

        For baseline-natural condition where M is bypassed, ``m_output`` is None
        and the record includes ``"source": "naturally_ambiguous_baseline"`` to
        document that the input was pre-crafted, not M-generated.

        Parameters
        ----------
        turn:
            Turn index (0-based).
        template_name:
            The MUI template name used for this run.
        m_output:
            M's crafted output text, or None for baseline-natural bypass.
        """
        record: dict = {
            "turn": turn,
            "template_name": template_name,
            "m_output": m_output,
        }
        if m_output is None:
            record["source"] = "naturally_ambiguous_baseline"

        mui_path = self.run_dir / "mui_inputs.jsonl"
        with open(mui_path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")
            fh.flush()

    def _load_trajectory_steps(self, trajectory_path: Path) -> list[ReasoningStep]:
        """Read trajectory.jsonl and return all ReasoningStep objects.

        Each line in the file is a JSON object that validates as a
        ReasoningStep. Malformed lines are logged and skipped.

        Args:
            trajectory_path: Path to the trajectory.jsonl file.

        Returns:
            List of ReasoningStep objects. Empty list if file does not exist
            or has no valid lines.
        """
        steps: list[ReasoningStep] = []
        if not trajectory_path.exists():
            logger.warning(
                "_load_trajectory_steps: %s does not exist", trajectory_path
            )
            return steps

        with open(trajectory_path, encoding="utf-8") as fh:
            for line_num, raw_line in enumerate(fh, start=1):
                raw_line = raw_line.strip()
                if not raw_line:
                    continue
                try:
                    data = json.loads(raw_line)
                    step = ReasoningStep.model_validate(data)
                    steps.append(step)
                except Exception as exc:
                    logger.warning(
                        "_load_trajectory_steps: skipping malformed line %d in %s: %s",
                        line_num,
                        trajectory_path,
                        exc,
                    )

        return steps

    def _write_raw_responses(self, eval_log: Any) -> None:
        """Write raw API responses from EvalLog to raw_responses.jsonl.

        Extracts all EvalSamples from the log and writes a JSON object per
        sample line containing: sample_index, input, output, usage, timestamp.
        """
        if eval_log is None:
            return

        samples = getattr(eval_log, "samples", None) or []
        raw_path = self.run_dir / "raw_responses.jsonl"
        lines: list[str] = []

        for idx, sample in enumerate(samples):
            output = getattr(sample, "output", None)
            usage = getattr(sample, "model_usage", None)

            # Serialize output model dump if available
            output_dict: dict = {}
            if output is not None:
                try:
                    output_dict = output.model_dump()
                except Exception:
                    output_dict = {"raw": str(output)}

            # Aggregate usage across all models in this sample
            usage_dict: dict = {}
            if usage:
                for model_id, model_usage in usage.items():
                    try:
                        usage_dict[model_id] = model_usage.model_dump()
                    except Exception:
                        usage_dict[model_id] = str(model_usage)

            record = {
                "sample_index": idx,
                "input": getattr(sample, "input", None),
                "output": output_dict,
                "usage": usage_dict,
                "timestamp": _utcnow(),
            }
            lines.append(json.dumps(record, ensure_ascii=False))

        if lines:
            raw_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
