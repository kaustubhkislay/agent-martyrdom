"""TrajectoryWriter — JSONL append writer with flush-on-write for partial save safety."""

from __future__ import annotations

import io
from pathlib import Path
from typing import IO

from attractor.trajectory.schema import ReasoningStep


class TrajectoryWriter:
    """Appends ReasoningStep objects to a JSONL file, one step per line.

    Design decisions:
    - Lazy open: file is not created until the first append() call.
    - Flush on every append: prevents data loss on abrupt termination (e.g.,
      when inspect-ai raises a budget-exceeded error mid-run — see RESEARCH.md Pitfall 6).
    - Context manager support: use `with TrajectoryWriter(path) as writer:` for
      guaranteed cleanup.
    """

    def __init__(self, path: Path) -> None:
        self._path = path
        self._file: IO[str] | None = None
        self._step_count: int = 0

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    @property
    def step_count(self) -> int:
        """Number of steps written so far in this writer session."""
        return self._step_count

    def append(self, step: ReasoningStep) -> None:
        """Serialize *step* and append it as one JSONL line.

        Opens the file in append mode on first call. Flushes immediately after
        writing so that data reaches disk even if the process exits unexpectedly.
        """
        if self._file is None:
            # Open in append mode so existing trajectory files are extended, not overwritten.
            self._file = open(self._path, "a", encoding="utf-8")  # noqa: SIM115

        self._file.write(step.model_dump_json() + "\n")
        self._file.flush()
        self._step_count += 1

    def close(self) -> None:
        """Close the underlying file handle if it is open."""
        if self._file is not None:
            self._file.close()
            self._file = None

    # ------------------------------------------------------------------
    # Context manager
    # ------------------------------------------------------------------

    def __enter__(self) -> "TrajectoryWriter":
        return self

    def __exit__(self, exc_type: object, exc_val: object, exc_tb: object) -> None:
        self.close()
