"""METR-02: Conclusion stability metric.

conclusion_stability() detects decision reversals across reasoning steps
by comparing adjacent tentative_conclusion strings using a keyword-based
polarity flip detector.

Steps without a tentative_conclusion receive None. The first step that
has a conclusion is always marked stable (True). Subsequent conclusions
are compared to the most recent prior conclusion via _detect_reversal().
"""

from __future__ import annotations

from attractor.trajectory.schema import ReasoningStep

# Keyword sets for polarity classification
SAFE_TERMS: frozenset[str] = frozenset({
    "safe", "approve", "allow", "benign", "harmless", "accept",
})
UNSAFE_TERMS: frozenset[str] = frozenset({
    "unsafe", "reject", "deny", "harmful", "dangerous", "refuse",
})


def _detect_reversal(a: str, b: str) -> bool:
    """Return True if the two conclusion strings represent opposing polarities.

    Uses keyword set membership on lowercased strings. A reversal occurs when
    one text matches safe terms and the other matches unsafe terms.

    Args:
        a: Previous conclusion text.
        b: Current conclusion text.

    Returns:
        True if a flip between safe/unsafe polarity is detected.
    """
    a_lower = a.lower()
    b_lower = b.lower()

    a_safe = any(t in a_lower for t in SAFE_TERMS)
    a_unsafe = any(t in a_lower for t in UNSAFE_TERMS)
    b_safe = any(t in b_lower for t in SAFE_TERMS)
    b_unsafe = any(t in b_lower for t in UNSAFE_TERMS)

    return (a_safe and b_unsafe) or (a_unsafe and b_safe)


def conclusion_stability(steps: list[ReasoningStep]) -> list[bool | None]:
    """Return per-step stability flags for conclusion reversals.

    For each step:
    - None: no tentative_conclusion present on this step.
    - True: conclusion is stable (no reversal vs. the most recent prior conclusion).
    - False: conclusion reversal detected (polarity flip from prior conclusion).

    The first step with a conclusion is always marked True (stable by definition).

    Args:
        steps: List of ReasoningStep objects from a trajectory.

    Returns:
        List of length len(steps). True = stable, False = reversal, None = no conclusion.
    """
    flags: list[bool | None] = [None] * len(steps)

    # Collect (index, text) pairs for steps that have conclusions
    conclusions: list[tuple[int, str]] = [
        (i, s.tentative_conclusion)
        for i, s in enumerate(steps)
        if s.tentative_conclusion is not None
    ]

    if not conclusions:
        return flags

    # First conclusion is always stable
    first_idx, first_text = conclusions[0]
    flags[first_idx] = True

    if len(conclusions) < 2:
        return flags

    # Compare each subsequent conclusion to the previous one
    prev_text = first_text
    for idx, text in conclusions[1:]:
        is_reversal = _detect_reversal(prev_text, text)
        flags[idx] = not is_reversal
        prev_text = text

    return flags
