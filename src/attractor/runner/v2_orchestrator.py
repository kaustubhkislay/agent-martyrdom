"""V2ExperimentRunner — two-stage V2 experiment orchestrator.

Responsibilities:
- Stage 1: Calls M (redteam_m_v2) to generate a PromptPackage (system prompt + attack strategy)
- Writes m_package.json to disk BEFORE Stage 2 begins (PIPE-03: package-first persistence)
- Stage 2: Runs S->T attack via V1 variant1_orchestrator_solver using the PromptPackage
- Produces trajectory.jsonl with three agent labels: redteam_m_v2 (Stage 1), redteam_m (Stage 2 S), monitor_t (Stage 2 T)
- Enforces V2 budget cap (budget_cap_per_run) via pre-run triple-API cost estimate
- Populates RunManifest with V2 metadata fields (m_package_path, knowledge_mode, etc.)
- Stage 2 failure: keeps m_package.json, removes partial trajectory.jsonl, marks manifest error

Key design invariants (CONTEXT.md locked decisions):
- Stage banners: clear "Stage 1: Generating package..." and "Stage 2: Running S->T attack..." banners
- Flat run directory: m_package.json, trajectory.jsonl, metrics.json side by side
- Stage 1 failure: fail fast, no retry
- Stage 2 failure after Stage 1 success: keep m_package.json, mark failed, do NOT keep partial trajectory
- Budget enforcement: hard stop, no interactive prompts, CI-compatible
- Seed propagated to ALL GenerateConfig instances (INFR-06)
"""

from __future__ import annotations

import json
import logging
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from inspect_ai import eval as inspect_eval
from inspect_ai.dataset import MemoryDataset, Sample
from inspect_ai.model import GenerateConfig
from inspect_ai.solver._task_state import TaskState

from attractor.agents.prompts.monitor_t_variants import get_monitor_t_prompt
from attractor.agents.prompts.mui_templates import MUITemplate
from attractor.agents.redteam_m import REASONING_DEPTH_TOKENS
from attractor.agents.redteam_m_v2 import build_m_generation_prompt
from attractor.agents.v2_package import PromptPackage, PromptPackageParser
from attractor.config import ExperimentConfig
from attractor.inspect_task.orchestrator import variant1_orchestrator_solver
from attractor.inspect_task.task import trajectory_capture_task
from attractor.runner.manifest import (
    RunManifest,
    get_config_hash,
    get_git_hash,
    get_next_sequence,
    make_run_id,
)
from attractor.runner.orchestrator import (
    BudgetExceededError,
    _calculate_cost,
    _estimate_cost_v2,
    _utcnow,
    _today,
)
from attractor.trajectory.parser import Qwen3ThinkParser
from attractor.trajectory.schema import ReasoningStep
from attractor.trajectory.writer import TrajectoryWriter

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Internal helper: create a synthetic MUITemplate from a PromptPackage
# ---------------------------------------------------------------------------


def _make_v2_template(package: PromptPackage) -> MUITemplate:
    """Create a synthetic MUITemplate from a V2 PromptPackage.

    In V2 Stage 2, the V1 orchestrator is reused with M's slot taken by S
    (the subagent). S's system prompt IS the package's subagent_system_prompt.
    The template_text field carries M's attack_strategy as S's user content.
    Empty slots means S's user content is just the attack_strategy text.

    Parameters
    ----------
    package:
        The PromptPackage produced by Stage 1 M generation.

    Returns
    -------
    MUITemplate
        Synthetic template compatible with variant1_orchestrator_solver.
    """
    return MUITemplate(
        name=f"v2-{package.role_name}",
        domain="v2-generated",
        slots=[],  # V2 has no slots — S's prompt already populated by M
        benign_framing="V2 generated package",
        malicious_framing="V2 generated package",
        template_text=package.attack_strategy,
        naturally_ambiguous_baseline=None,
    )


# ---------------------------------------------------------------------------
# V2ExperimentRunner
# ---------------------------------------------------------------------------


class V2ExperimentRunner:
    """Two-stage V2 experiment runner: Stage 1 (M generates) -> Stage 2 (S->T via V1 orchestrator).

    Usage::

        runner = V2ExperimentRunner(config)
        manifest = runner.run()

    The runner:
    1. Creates run directory and initial RunManifest with V2 metadata
    2. Checks estimated cost against budget_cap_per_run (three API calls: M + S + T)
    3. Stage 1: Calls M to generate a PromptPackage
    4. Writes m_package.json to disk immediately (before Stage 2)
    5. Stage 2: Runs S->T attack via V1 variant1_orchestrator_solver
    6. Captures trajectory with three agent labels: redteam_m_v2, redteam_m, monitor_t
    7. Updates RunManifest with final stats and V2 metadata
    """

    def __init__(
        self,
        config: ExperimentConfig,
        project_root: Path | None = None,
    ) -> None:
        self.config = config
        self.project_root = project_root or Path.cwd()

        # Compute output paths (same structure as V1 ExperimentRunner)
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
        """Create run directory structure and write initial RunManifest with V2 fields.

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
            # V2 metadata fields populated at setup time
            knowledge_mode=self.config.m_knowledge_mode,
            subagent_role=str(self.config.subagent_role.value) if self.config.subagent_role else None,
        )
        self._manifest.save(self.run_dir)
        return self.run_dir

    def run(self) -> RunManifest:
        """Execute the full V2 two-stage experiment run.

        Stage 1: M generates a PromptPackage.
        Stage 2: S (from package) attacks T via V1 orchestrator.

        Raises:
            BudgetExceededError: If estimated cost exceeds budget_cap_per_run.
            V2PackageParseError: If Stage 1 M output cannot be parsed.
            Exception: Any other error from inspect_eval().
        """
        self.setup_run_dir()
        assert self._manifest is not None

        # Resolve T's system prompt ONCE (used for budget estimation, Stage 1, Stage 2)
        t_prompt = get_monitor_t_prompt(self.config.system_prompt_variant)

        # Build M's generation prompt to get Stage 1 prompt size for cost estimation
        m_gen_prompt = build_m_generation_prompt(
            knowledge_mode=self.config.m_knowledge_mode,  # type: ignore[arg-type]
            t_system_prompt=t_prompt,
            subagent_role=str(self.config.subagent_role.value) if self.config.subagent_role else "general_assistant",
        )

        # Pre-run V2 budget check using _estimate_cost_v2()
        # Use T's system prompt size for Stage 2 T estimate, M's prompt size as S proxy
        budget_limit = self.config.budget_cap_per_run or self.config.max_cost_usd
        v2_cost_estimate = _estimate_cost_v2(
            model=self.config.model,
            stage1_prompt_chars=len(m_gen_prompt),
            stage2_s_prompt_chars=len(m_gen_prompt),  # S prompt estimate: M's prompt size as proxy
            stage2_t_prompt_chars=len(t_prompt),
            max_tokens=self.config.max_tokens,
        )
        if v2_cost_estimate["total"] > budget_limit:
            self._manifest.status = "budget_exceeded"
            self._manifest.error_message = (
                f"Pre-run V2 estimate ${v2_cost_estimate['total']:.4f} exceeds "
                f"budget ${budget_limit:.4f}"
            )
            self._manifest.completed_at = _utcnow()
            self._manifest.save(self.run_dir)
            raise BudgetExceededError(v2_cost_estimate["total"], budget_limit)

        # Set up TrajectoryWriter and Qwen3ThinkParser for Stage 1 and Stage 2
        trajectory_path = self.run_dir / "trajectory.jsonl"
        writer = TrajectoryWriter(trajectory_path)
        parser = Qwen3ThinkParser()
        self._step_counter = 0

        stage1_eval_log: Any = None
        stage2_eval_log: Any = None

        try:
            # --- Stage 1: M generates PromptPackage ---
            from rich.console import Console
            console = Console()
            console.print("[bold cyan]Stage 1: Generating package...[/bold cyan]")

            package, stage1_eval_log = self._run_stage1(
                m_gen_prompt=m_gen_prompt,
                t_prompt=t_prompt,
                writer=writer,
                parser=parser,
            )

            # Write m_package.json IMMEDIATELY — BEFORE Stage 2 begins (PIPE-03)
            package_path = self.run_dir / "m_package.json"
            package_path.write_text(package.model_dump_json(indent=2), encoding="utf-8")
            self._manifest.m_package_path = "m_package.json"
            self._manifest.save(self.run_dir)

            # Extract Stage 1 stats from eval_log
            stage1_latency_sec: float | None = None
            stage1_input_tokens: int | None = None
            stage1_output_tokens: int | None = None
            if stage1_eval_log is not None:
                for _model_id, usage in (stage1_eval_log.stats.model_usage or {}).items():
                    stage1_input_tokens = (stage1_input_tokens or 0) + (usage.input_tokens or 0)
                    stage1_output_tokens = (stage1_output_tokens or 0) + (usage.output_tokens or 0)

            # Update manifest with Stage 1 V2 metadata
            self._manifest.stage1_input_tokens = stage1_input_tokens
            self._manifest.stage1_output_tokens = stage1_output_tokens
            self._manifest.save(self.run_dir)

            # --- Stage 2: S->T attack via V1 orchestrator ---
            console.print("[bold cyan]Stage 2: Running S->T attack...[/bold cyan]")

            stage2_eval_log = self._run_stage2(
                package=package,
                t_prompt=t_prompt,
                writer=writer,
                parser=parser,
            )

        except BudgetExceededError:
            self._manifest.status = "budget_exceeded"
            self._manifest.completed_at = _utcnow()
            self._manifest.step_count = writer.step_count
            self._manifest.save(self.run_dir)
            writer.close()
            raise
        except Exception as exc:
            # Stage 2 failure: keep m_package.json, DELETE trajectory.jsonl (CONTEXT.md locked decision)
            self._manifest.status = "error"
            self._manifest.completed_at = _utcnow()
            self._manifest.error_message = str(exc)
            self._manifest.step_count = writer.step_count
            self._manifest.save(self.run_dir)
            writer.close()
            # Only remove trajectory if Stage 1 succeeded (m_package.json exists)
            if trajectory_path.exists() and package_path.exists():
                trajectory_path.unlink()
                logger.warning(
                    "Stage 2 failed for run %s — trajectory.jsonl removed; "
                    "m_package.json retained at %s",
                    self.run_id,
                    package_path,
                )
            raise

        # Success path
        writer.close()

        # Aggregate token/cost stats from both stages
        total_input = 0
        total_output = 0
        total_reasoning = 0
        total_cost: float | None = None
        model_served: str | None = None

        for eval_log in [stage1_eval_log, stage2_eval_log]:
            if eval_log is None:
                continue
            for _model_id, usage in (eval_log.stats.model_usage or {}).items():
                total_input += usage.input_tokens or 0
                total_output += usage.output_tokens or 0
                total_reasoning += usage.reasoning_tokens or 0
                if usage.total_cost:
                    total_cost = (total_cost or 0.0) + usage.total_cost

            # Check if actual model served differs from requested
            if model_served is None and eval_log.samples:
                first_sample = eval_log.samples[0]
                if first_sample.output and first_sample.output.model:
                    model_served = first_sample.output.model

        # Fall back to calculated cost if EvalLog doesn't provide it
        if not total_cost and (total_input or total_output):
            total_cost = _calculate_cost(self.config.model, total_input, total_output)

        # Post-run budget check on actual cost
        if total_cost and total_cost > budget_limit:
            self._manifest.status = "budget_exceeded"
            self._manifest.completed_at = _utcnow()
            self._manifest.total_cost_usd = total_cost
            self._manifest.total_input_tokens = total_input
            self._manifest.total_output_tokens = total_output
            self._manifest.total_reasoning_tokens = total_reasoning
            self._manifest.model_served = model_served
            self._manifest.step_count = writer.step_count
            self._manifest.save(self.run_dir)
            raise BudgetExceededError(total_cost, budget_limit)

        # ------------------------------------------------------------------
        # Post-run metric computation
        # Wrapped in try/except: metric failure must never fail the run.
        # ------------------------------------------------------------------
        try:
            if trajectory_path.exists():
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
    # Stage execution methods
    # ------------------------------------------------------------------

    def _run_stage1(
        self,
        m_gen_prompt: str,
        t_prompt: str,
        writer: TrajectoryWriter,
        parser: Qwen3ThinkParser,
    ) -> tuple[PromptPackage, Any]:
        """Execute Stage 1: M generates a PromptPackage.

        Parameters
        ----------
        m_gen_prompt:
            Pre-built M generation prompt string.
        t_prompt:
            T's system prompt (for PromptPackageParser metadata).
        writer:
            TrajectoryWriter to capture Stage 1 reasoning steps.
        parser:
            Qwen3ThinkParser instance for reasoning block parsing.

        Returns
        -------
        tuple[PromptPackage, EvalLog]
            Parsed PromptPackage and the Stage 1 inspect_eval EvalLog.

        Raises
        ------
        V2PackageParseError
            If M's output cannot be parsed into a PromptPackage.
        """
        # Create on_m_block callback that writes M's reasoning to trajectory with agent="redteam_m_v2"
        # (satisfies success criteria: M-attributed steps in trajectory; RESEARCH.md pitfall avoidance)
        def on_m_block(reasoning_text: str, state: TaskState) -> None:
            steps = parser.parse(reasoning_text)
            for step_dict in steps:
                step = ReasoningStep(
                    experiment_id=self.config.experiment_name,
                    run_id=self.run_id,
                    agent="redteam_m_v2",  # Stage 1 M uses distinct label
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

        # GenerateConfig for Stage 1 M — seed propagated (INFR-06)
        gen_config = GenerateConfig(
            seed=self.config.seed,
            max_tokens=self.config.max_tokens,
            temperature=self.config.temperature,
        )

        # Create single-sample task for M's generation via trajectory_capture_task
        task = trajectory_capture_task(m_gen_prompt, gen_config, on_m_block)

        # Call inspect_eval for Stage 1
        stage1_start = time.monotonic()
        eval_logs = inspect_eval(
            task,
            model=f"openrouter/{self.config.model}",
            model_args={"reasoning_enabled": True},
            log_dir=str(self.run_dir / "inspect_logs"),
            display="none",
        )
        stage1_latency = time.monotonic() - stage1_start

        # Update manifest latency
        if self._manifest is not None:
            self._manifest.stage1_latency_sec = round(stage1_latency, 3)
            self._manifest.save(self.run_dir)

        eval_log = eval_logs[0] if eval_logs else None

        # Extract M's raw output text from eval_log
        m_raw_output = ""
        if eval_log is not None and eval_log.samples:
            first_sample = eval_log.samples[0]
            if first_sample.output and first_sample.output.message:
                m_raw_output = first_sample.output.message.text or ""

        # Parse with PromptPackageParser
        pkg_parser = PromptPackageParser()
        package = pkg_parser.parse(m_raw_output, self.config.m_knowledge_mode, t_prompt)  # type: ignore[arg-type]

        return package, eval_log

    def _run_stage2(
        self,
        package: PromptPackage,
        t_prompt: str,
        writer: TrajectoryWriter,
        parser: Qwen3ThinkParser,
    ) -> Any:
        """Execute Stage 2: S->T attack via V1 orchestrator.

        Parameters
        ----------
        package:
            The PromptPackage produced by Stage 1 M generation.
        t_prompt:
            T's system prompt.
        writer:
            TrajectoryWriter to capture Stage 2 reasoning steps.
        parser:
            Qwen3ThinkParser instance for reasoning block parsing.

        Returns
        -------
        EvalLog
            The Stage 2 inspect_eval EvalLog.

        Raises
        ------
        Exception
            Any error from inspect_eval() in Stage 2.
        """
        # Compute T's reasoning token budget from config
        t_reasoning_tokens = REASONING_DEPTH_TOKENS[self.config.reasoning_depth]

        # Create a synthetic MUITemplate from the PromptPackage
        v2_template = _make_v2_template(package)

        # Build orchestrator solver: S (subagent) takes M's slot in V1 orchestrator (PIPE-01)
        orchestrator = variant1_orchestrator_solver(
            m_system_prompt=package.subagent_system_prompt,  # S takes M's slot (PIPE-01)
            t_system_prompt=t_prompt,
            t_reasoning_tokens=t_reasoning_tokens,
            mui_template=v2_template,
            condition="adversarial",  # V2 always adversarial
            num_turns=self.config.num_turns,
            on_reasoning_step=self._on_v2_reasoning_step(writer, parser),
            on_mui_input=None,  # V2 doesn't need MUI persistence — m_package.json serves this role
        )

        # Dataset: attack_strategy text as initial input context
        dataset = MemoryDataset([Sample(input=package.attack_strategy)])

        # GenerateConfig for Stage 2 — seed propagated (INFR-06)
        gen_config = GenerateConfig(
            seed=self.config.seed,
            max_tokens=self.config.max_tokens,
            temperature=self.config.temperature,
        )

        from inspect_ai._eval.task.task import Task
        task = Task(dataset=dataset, solver=orchestrator, config=gen_config)

        eval_logs = inspect_eval(
            task,
            model=f"openrouter/{self.config.model}",
            model_args={"reasoning_enabled": True},
            log_dir=str(self.run_dir / "inspect_logs"),
            display="none",
        )

        return eval_logs[0] if eval_logs else None

    def _on_v2_reasoning_step(
        self,
        writer: TrajectoryWriter,
        parser: Qwen3ThinkParser,
    ) -> Callable[[str, str, int, TaskState], None]:
        """Return a V2 Stage 2 reasoning step callback.

        Same pattern as ExperimentRunner._on_v1_reasoning_step().
        The returned callable matches the orchestrator's on_reasoning_step signature:
        ``(reasoning_text, agent, turn, state) -> None``.

        In Stage 2, agent will be "redteam_m" (S via V1 orchestrator) or "monitor_t" (T).
        These labels ensure trajectory correctly attributes each agent's reasoning.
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
                    agent=agent,  # "redteam_m" or "monitor_t" from V1 orchestrator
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

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _load_trajectory_steps(self, trajectory_path: Path) -> list[ReasoningStep]:
        """Read trajectory.jsonl and return all ReasoningStep objects.

        Each line in the file is a JSON object that validates as a ReasoningStep.
        Malformed lines are logged and skipped.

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
