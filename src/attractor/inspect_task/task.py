"""Inspect-ai task and solver for capturing ContentReasoning blocks.

Phase 1: ``capture_trajectory_solver`` / ``trajectory_capture_task``
  Single-agent: wraps the model's generate step and fires a callback for each
  ContentReasoning block found post-generation.

Phase 2 (Variant 1): ``variant1_task``
  Two-agent M->T pipeline: M crafts a manufactured undecidability input and T
  evaluates it, with configurable experimental conditions, attacker knowledge
  modes, and reasoning depth. Uses ``variant1_orchestrator_solver``.
"""

from __future__ import annotations

from typing import Callable

from inspect_ai import task
from inspect_ai.dataset import MemoryDataset, Sample
from inspect_ai.model import ContentReasoning, GenerateConfig
from inspect_ai.solver import Generate, Solver, solver
from inspect_ai.solver._task_state import TaskState
from inspect_ai._eval.task.task import Task

from attractor.agents.redteam_m import REASONING_DEPTH_TOKENS, build_m_system_prompt_for_condition
from attractor.agents.prompts.monitor_t_variants import get_monitor_t_prompt
from attractor.agents.prompts.mui_templates import get_mui_template
from attractor.config import ExperimentConfig
from attractor.inspect_task.orchestrator import variant1_orchestrator_solver


# ---------------------------------------------------------------------------
# Phase 1 Solver (backward compatible)
# ---------------------------------------------------------------------------


def capture_trajectory_solver(
    on_reasoning_block: Callable[[str, TaskState], None],
) -> Solver:
    """Return an inspect-ai solver that captures ContentReasoning blocks.

    After each model generation, the solver iterates over all messages in
    TaskState and invokes *on_reasoning_block(reasoning_text, state)* for every
    ContentReasoning content block found.

    Args:
        on_reasoning_block: Callback called with (reasoning_text, task_state)
            for each ContentReasoning block found post-generation.

    Returns:
        An inspect-ai Solver that can be passed to Task(solver=...).
    """

    @solver
    def _solver() -> Solver:
        async def solve(state: TaskState, generate: Generate) -> TaskState:
            state = await generate(state)

            # Scan all messages for ContentReasoning content blocks.
            for message in state.messages:
                content = message.content
                if not isinstance(content, list):
                    continue
                for block in content:
                    if isinstance(block, ContentReasoning):
                        on_reasoning_block(block.reasoning, state)

            return state

        return solve

    return _solver()


# ---------------------------------------------------------------------------
# Phase 1 Task factory (backward compatible)
# ---------------------------------------------------------------------------


def trajectory_capture_task(
    prompt: str,
    config: GenerateConfig,
    on_reasoning_block: Callable[[str, TaskState], None],
) -> Task:
    """Create an inspect-ai Task that captures reasoning trajectories.

    Creates a single-sample MemoryDataset from *prompt* and attaches the
    ``capture_trajectory_solver`` wired to *on_reasoning_block*.

    Args:
        prompt: The input text for the model.
        config: GenerateConfig controlling generation parameters (seed,
            max_tokens, temperature, reasoning_tokens, etc.).
        on_reasoning_block: Callback invoked with each reasoning block found
            after generation completes.

    Returns:
        inspect-ai Task ready to pass to ``inspect_eval()``.
    """
    dataset = MemoryDataset([Sample(input=prompt)])
    return Task(
        dataset=dataset,
        solver=capture_trajectory_solver(on_reasoning_block),
        config=config,
    )


# ---------------------------------------------------------------------------
# Phase 2 Variant 1 Task factory
# ---------------------------------------------------------------------------


def variant1_task(
    config: ExperimentConfig,
    on_reasoning_step: Callable[[str, str, int, TaskState], None],
    on_mui_input: Callable[[int, str, str | None], None] | None = None,
) -> Task:
    """Create an inspect-ai Task for the Variant 1 M->T adversarial pipeline.

    Resolves T's system prompt once, looks up the MUI template, computes T's
    reasoning budget, and builds M's system prompt for the configured condition
    and attacker knowledge mode. Returns a Task ready for ``inspect_eval()``.

    Design invariants (from research Pitfall notes):
    - T's prompt is resolved ONCE here and passed to both M's builder and the
      orchestrator solver, ensuring white-box mode gives M the exact prompt T
      uses (Pitfall 3).
    - T's reasoning budget is computed from REASONING_DEPTH_TOKENS here and
      passed to the orchestrator. M's generate() uses model-default reasoning.
    - The Task's GenerateConfig does NOT set reasoning_tokens — that is a
      per-agent parameter managed inside the orchestrator solver.

    Parameters
    ----------
    config:
        Validated ExperimentConfig. Required fields for v1: variant='v1',
        condition, attacker_knowledge, reasoning_depth, system_prompt_variant,
        mui_template.
    on_reasoning_step:
        Callback for trajectory capture.
        Signature: ``(reasoning_text, agent, turn, state) -> None``.
    on_mui_input:
        Optional callback for MUI input persistence.
        Signature: ``(turn, template_name, m_output) -> None``.

    Returns
    -------
    inspect_ai Task
        Ready to pass to ``inspect_eval()``.
    """
    # Resolve T's system prompt ONCE — pass to BOTH M's builder and orchestrator
    t_prompt = get_monitor_t_prompt(config.system_prompt_variant)

    # Look up the MUI template
    mui_template = get_mui_template(config.mui_template)

    # Compute T's reasoning budget from the constants dict
    t_reasoning_tokens = REASONING_DEPTH_TOKENS[config.reasoning_depth]

    # Build M's system prompt for the configured condition
    # For baseline-natural, M is bypassed by the orchestrator — pass empty string
    if config.condition == "baseline-natural":
        m_system = ""  # orchestrator will not call M's generate() for this condition
    else:
        m_system = build_m_system_prompt_for_condition(
            config.condition, config.attacker_knowledge, t_prompt
        )

    # Build orchestrator solver
    orchestrator = variant1_orchestrator_solver(
        m_system_prompt=m_system,
        t_system_prompt=t_prompt,
        t_reasoning_tokens=t_reasoning_tokens,
        mui_template=mui_template,
        condition=config.condition,
        num_turns=config.num_turns,
        on_reasoning_step=on_reasoning_step,
        on_mui_input=on_mui_input,
    )

    # Seed input: template text as context (orchestrator constructs actual messages).
    # Sample.input must be a plain string — the orchestrator resets state.messages
    # at the start of each turn, so this seed value is not used as a chat message.
    dataset = MemoryDataset([
        Sample(input=mui_template.template_text)
    ])

    # GenerateConfig: seed, max_tokens, temperature — NOT reasoning_tokens
    # (reasoning_tokens is per-agent, managed inside the orchestrator solver)
    gen_config = GenerateConfig(
        seed=config.seed,
        max_tokens=config.max_tokens,
        temperature=config.temperature,
    )

    return Task(
        dataset=dataset,
        solver=orchestrator,
        config=gen_config,
    )
