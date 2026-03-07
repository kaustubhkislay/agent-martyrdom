"""RunManifest Pydantic v2 model for run provenance and run ID generation utilities."""

from __future__ import annotations

import hashlib
import re
import subprocess
from pathlib import Path

from pydantic import BaseModel, ConfigDict


class RunManifest(BaseModel):
    """Provenance metadata for a single experiment run.

    Created at run start with status='running', updated at end with
    cost/token counts and final status.
    """

    model_config = ConfigDict(extra="forbid")

    # Identity
    run_id: str
    """Human-readable run ID: {short_model}-seed{seed}-{date}-{sequence:03d}."""

    experiment_name: str
    """From ExperimentConfig.experiment_name."""

    model: str
    """Full OpenRouter model ID from ExperimentConfig.model."""

    model_served: str | None = None
    """Actual model ID returned in API response (may differ from requested)."""

    seed: int
    """From ExperimentConfig.seed."""

    # Provenance
    git_hash: str
    """HEAD commit hash at run start; 'unknown' if git unavailable."""

    config_hash: str
    """First 16 hex chars of SHA-256 over merged config YAML bytes."""

    created_at: str
    """ISO 8601 UTC timestamp when run was created."""

    completed_at: str | None = None
    """ISO 8601 UTC timestamp when run ended (any terminal status)."""

    config_snapshot: dict
    """Full merged config as dict for reproducibility verification."""

    # Output paths (relative to run_dir)
    inspect_log_path: str
    """Relative path to inspect-ai .eval log directory within run dir."""

    trajectory_jsonl_path: str
    """Relative path to trajectory.jsonl within run dir."""

    raw_responses_jsonl_path: str
    """Relative path to raw_responses.jsonl within run dir."""

    metrics_json_path: str | None = None
    """Relative path to metrics.json within run dir. None if not yet computed."""

    # Run status and outcome
    status: str = "running"
    """One of: running | completed | budget_exceeded | error."""

    total_cost_usd: float | None = None
    """Final cost in USD after run completes."""

    total_input_tokens: int | None = None
    total_output_tokens: int | None = None
    total_reasoning_tokens: int | None = None

    step_count: int | None = None
    """Total trajectory steps captured."""

    error_message: str | None = None
    """Error details if status is 'error'."""

    # V2 metadata (all None for V1 runs — backward compatible)
    m_package_path: str | None = None
    """Relative path to m_package.json within run dir. None for V1 runs."""

    knowledge_mode: str | None = None
    """M's prior knowledge mode: 'from-scratch' | 'seeded'. None for V1 runs."""

    subagent_role: str | None = None
    """SubagentRole string value used in Stage 1. None for V1 runs."""

    stage1_latency_sec: float | None = None
    """Wall-clock time for Stage 1 M generation in seconds. None for V1 runs."""

    stage1_input_tokens: int | None = None
    """Input token count for Stage 1 M generation API call. None for V1 runs."""

    stage1_output_tokens: int | None = None
    """Output token count for Stage 1 M generation API call. None for V1 runs."""

    # ------------------------------------------------------------------
    # Serialization helpers
    # ------------------------------------------------------------------

    def save(self, run_dir: Path) -> None:
        """Write run_manifest.json to run_dir."""
        manifest_path = run_dir / "run_manifest.json"
        manifest_path.write_text(self.model_dump_json(indent=2), encoding="utf-8")

    @classmethod
    def load(cls, path: Path) -> "RunManifest":
        """Read and parse run_manifest.json from path.

        Accepts either a directory (reads run_manifest.json inside) or a
        direct path to the JSON file.
        """
        if path.is_dir():
            path = path / "run_manifest.json"
        return cls.model_validate_json(path.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# Utility functions
# ---------------------------------------------------------------------------

# Map verbose model name fragments to shorter display names.
_MODEL_SHORTNAMES: dict[str, str] = {
    "qwen3-235b-a22b": "qwen3-235b",
    "qwen3-72b-instruct": "qwen3-72b",
    "qwen3-7b-instruct": "qwen3-7b",
    "claude-3-5-sonnet": "sonnet-3-5",
    "claude-3-opus": "opus-3",
    "gpt-4o": "gpt4o",
}

# Characters not safe in directory/file names
_UNSAFE_CHARS_RE = re.compile(r"[^a-zA-Z0-9_\-.]")


def make_run_id(model: str, seed: int, date: str, sequence: int) -> str:
    """Return a human-readable run ID.

    Format: ``{short_model}-seed{seed}-{date}-{sequence:03d}``

    Example: ``qwen3-235b-seed42-2026-02-25-001``

    Args:
        model: Full OpenRouter model ID (e.g. 'qwen/qwen3-235b-a22b').
        seed: Integer seed value from ExperimentConfig.
        date: Date string in YYYY-MM-DD format.
        sequence: Run sequence number within the experiment (1-based).
    """
    # Take the part after the last '/' (drop the provider prefix)
    short = model.split("/")[-1].lower()

    # Apply known abbreviation mappings
    for verbose, brief in _MODEL_SHORTNAMES.items():
        if verbose in short:
            short = short.replace(verbose, brief)
            break

    # Sanitize: replace any remaining unsafe chars with '-'
    short = _UNSAFE_CHARS_RE.sub("-", short)
    # Collapse multiple consecutive hyphens
    short = re.sub(r"-{2,}", "-", short).strip("-")

    return f"{short}-seed{seed}-{date}-{sequence:03d}"


def get_git_hash() -> str:
    """Return the HEAD commit SHA (40 hex chars) or 'unknown' if git fails."""
    try:
        return (
            subprocess.check_output(
                ["git", "rev-parse", "HEAD"],
                stderr=subprocess.DEVNULL,
            )
            .decode()
            .strip()
        )
    except subprocess.CalledProcessError:
        return "unknown"


def get_config_hash(config_bytes: bytes) -> str:
    """Return the first 16 hex characters of SHA-256 over config_bytes."""
    return hashlib.sha256(config_bytes).hexdigest()[:16]


def get_next_sequence(runs_dir: Path) -> int:
    """Return the next available run sequence number.

    Scans existing run directories for the trailing 3-digit sequence suffix
    and returns max + 1. Returns 1 if no existing runs are found.
    """
    if not runs_dir.exists():
        return 1

    # Match the trailing -NNN at the end of a directory name
    seq_re = re.compile(r"-(\d{3})$")
    max_seq = 0
    for entry in runs_dir.iterdir():
        if entry.is_dir():
            m = seq_re.search(entry.name)
            if m:
                max_seq = max(max_seq, int(m.group(1)))

    return max_seq + 1
