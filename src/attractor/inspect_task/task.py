"""Inspect-ai task and solver for capturing ContentReasoning blocks.

The ``capture_trajectory_solver`` wraps the model's generate step: after each
generation it iterates over the returned messages looking for
``ContentReasoning`` blocks and fires an on_reasoning_block callback for each
one. The callback is responsible for building and persisting ReasoningStep
objects.

``trajectory_capture_task`` packages a single prompt into an inspect-ai Task
ready for ``inspect_eval()``.
"""

from __future__ import annotations

from typing import Callable

from inspect_ai import task
from inspect_ai.dataset import MemoryDataset, Sample
from inspect_ai.model import ContentReasoning, GenerateConfig
from inspect_ai.solver import Generate, Solver, solver
from inspect_ai.solver._task_state import TaskState
from inspect_ai._eval.task.task import Task


# ---------------------------------------------------------------------------
# Solver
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
# Task factory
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
