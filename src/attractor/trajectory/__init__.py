"""Trajectory capture and parsing package.

Public exports:
- ReasoningStep  — Pydantic model for one reasoning step (schema.py)
- ReasoningParser — pluggable parser protocol (parser.py)
- Qwen3ThinkParser — Qwen 3 think-block parser implementation (parser.py)
- TrajectoryWriter — JSONL append writer with flush-on-write (writer.py)
"""

from attractor.trajectory.schema import ReasoningStep
from attractor.trajectory.parser import ReasoningParser, Qwen3ThinkParser
from attractor.trajectory.writer import TrajectoryWriter

__all__ = [
    "ReasoningStep",
    "ReasoningParser",
    "Qwen3ThinkParser",
    "TrajectoryWriter",
]
