"""ReasoningStep Pydantic model — atomic unit of trajectory data."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class ReasoningStep(BaseModel):
    """One reasoning step captured from a model's think block.

    Each instance corresponds to one JSONL line in a trajectory file.
    Fields cover indexing (experiment/run/agent/turn/step), content
    (raw_text, token_count), annotation (tentative_conclusion, code flags),
    and extensible metadata.
    """

    model_config = ConfigDict(extra="forbid")

    # Indexing fields
    experiment_id: str = Field(..., description="Links step to its experiment")
    run_id: str = Field(..., description="Links step to specific run within experiment")
    agent: str = Field(
        ...,
        description=(
            "Which agent produced this step. "
            "Phase 1: 'single_agent'. Phase 2+: 'monitor_t' or 'redteam_m'."
        ),
    )
    turn: int = Field(..., description="Conversation turn number (Phase 1: always 0)")
    step_index: int = Field(
        ..., description="Ordinal position within this turn's reasoning (0-based)"
    )
    timestamp: str = Field(..., description="ISO 8601 UTC when this step was parsed")

    # Content fields
    raw_text: str = Field(..., description="Full text of this reasoning step")
    token_count: int | None = Field(
        default=None,
        description=(
            "Estimated token count for this step. "
            "Approximated as len(raw_text.split()) * 1.3 because inspect-ai does not "
            "provide per-block counts (see RESEARCH.md Pitfall 4)."
        ),
    )

    # Annotation fields
    tentative_conclusion: str | None = Field(
        default=None,
        description="Extracted decision/judgment the model reached at this step, if any",
    )
    contains_code: bool = Field(
        default=False,
        description="Flag for steps containing code snippets",
    )
    is_ambiguous: bool = Field(
        default=False,
        description="Flag for content that may need manual review (code, lists, formatting artifacts)",
    )

    # Extensible metadata
    metadata: dict = Field(
        default_factory=dict,
        description="Extensible metadata bag for future use",
    )
