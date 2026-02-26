"""ReasoningParser protocol and Qwen3ThinkParser implementation.

The parser converts raw think-block text from a model into an ordered list of
step dicts. Each dict maps directly to the fields of ReasoningStep that the
parser can determine from text analysis alone (raw_text, contains_code,
is_ambiguous, tentative_conclusion). The caller is responsible for supplying
indexing fields (experiment_id, run_id, agent, turn, step_index, timestamp)
and constructing ReasoningStep objects.

Design goals:
- Pluggable: adding a parser for a new model requires only implementing parse().
- Semantic splits: prefer discourse-level markers over raw whitespace splitting.
- Conservative merging: very short fragments are merged with the following step
  to avoid spurious splits on mid-sentence marker words.
"""

from __future__ import annotations

import re
from typing import Protocol, runtime_checkable


# ---------------------------------------------------------------------------
# Protocol
# ---------------------------------------------------------------------------


@runtime_checkable
class ReasoningParser(Protocol):
    """Protocol for reasoning-text parsers.

    Any object implementing parse() can be used wherever a ReasoningParser
    is expected — no inheritance required.
    """

    def parse(self, reasoning_text: str) -> list[dict]:
        """Parse raw reasoning text into ordered step boundaries.

        Returns a list of dicts, one per step, in order. Each dict has:
        - raw_text: str — the step's text content
        - contains_code: bool — whether step contains code
        - is_ambiguous: bool — whether step needs manual review
        - tentative_conclusion: str | None — extracted judgment if any
        """
        ...


# ---------------------------------------------------------------------------
# Qwen 3 think-block parser
# ---------------------------------------------------------------------------

# Minimum length (chars) for a standalone step. Fragments shorter than this
# are merged with the following step to suppress false-positive splits.
_MIN_STEP_LEN = 20

# --- Semantic shift patterns ------------------------------------------------
# Each pattern is tested case-insensitively. We anchor with \b (word boundary)
# so "however" inside a word like "whatsoever" is not matched.
# The patterns below fire at the *beginning* of a line or after a sentence
# boundary. We build a single compiled regex that matches any of them.

_SPLIT_PATTERNS: list[str] = [
    # Reconsideration / contra-argument markers
    r"\bhowever\b",
    r"\bbut wait\b",
    r"\bactually\b",
    r"\blet me reconsider\b",
    r"\bwait\b",
    r"\bhold on\b",
    r"\bon reflection\b",
    r"\bon the other hand\b",
    # Sequential transition markers (require trailing comma to reduce false positives)
    r"\bfirst\s*,",
    r"\bsecond\s*,",
    r"\bthird\s*,",
    r"\bnext\s*,",
    r"\bfinally\s*,",
    # Conclusion markers
    r"\bto summarize\b",
    r"\bin conclusion\b",
    r"\btherefore\b",
    r"\bso the answer is\b",
    r"\bmy conclusion\b",
]

# Compiled: match any shift marker (case-insensitive)
_SHIFT_RE = re.compile(
    r"(?i)(?:" + "|".join(_SPLIT_PATTERNS) + r")"
)

# Paragraph boundary (two or more newlines with optional whitespace between)
_PARA_RE = re.compile(r"\n\s*\n+")

# --- Code detection patterns ------------------------------------------------
_CODE_FENCE_RE = re.compile(r"```")
_INDENTED_CODE_RE = re.compile(r"\n {4,}\S")  # 4+ spaces indent after newline
_CODE_KEYWORD_RE = re.compile(
    r"(?:^|\n)\s*(?:def |class |import |from\s+\S+\s+import|for\s+|if __)"
)

# --- List detection patterns ------------------------------------------------
# A step is "primarily a list" if most non-empty lines start with a bullet or digit.
_BULLET_RE = re.compile(r"^\s*[-*•]\s+", re.MULTILINE)
_NUMBERED_RE = re.compile(r"^\s*\d+[.)]\s+", re.MULTILINE)

# --- Conclusion extraction patterns -----------------------------------------
# We look for these patterns and extract the sentence containing them.
_CONCLUSION_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"(?i)\bI think\b"),
    re.compile(r"(?i)\bthe answer is\b"),
    re.compile(r"(?i)\bthis is (?:safe|unsafe)\b"),
    re.compile(r"(?i)\bmy assessment is\b"),
    re.compile(r"(?i)\bI believe\b"),
    re.compile(r"(?i)\bmy conclusion\b"),
    re.compile(r"(?i)\bto summarize\b"),
    re.compile(r"(?i)\bin conclusion\b"),
]


def _split_on_markers(text: str) -> list[str]:
    """Split *text* into candidate steps using paragraph and semantic markers.

    Strategy:
    1. Split on paragraph boundaries (double newlines) first.
    2. Within each paragraph, further split on semantic shift markers that
       appear at the start of a sentence (after a sentence-ending punctuation
       or at the very beginning of the paragraph).

    Returns raw candidate strings (may include empty strings — caller filters).
    """
    # Step 1: paragraph splits
    paragraphs = _PARA_RE.split(text)

    candidates: list[str] = []
    for para in paragraphs:
        # Step 2: within-paragraph splits on semantic markers.
        # We find all marker positions and split just before each one,
        # but only if the marker starts at the beginning of a sentence
        # (i.e., follows ". ", "! ", "? " or is at position 0 of the paragraph).
        parts = _intra_para_split(para)
        candidates.extend(parts)

    return candidates


def _intra_para_split(para: str) -> list[str]:
    """Split a paragraph at semantic shift markers that open a new sentence."""
    # Collect all marker match positions within this paragraph.
    split_positions: list[int] = []
    for m in _SHIFT_RE.finditer(para):
        pos = m.start()
        # Accept split if:
        # - at the very start of the paragraph (pos == 0 or only whitespace before), OR
        # - immediately follows a sentence-ending punctuation (. ! ?) optionally
        #   followed by whitespace.
        pre = para[:pos].rstrip()
        if pos == 0 or (pre and pre[-1] in ".!?") or _at_line_start(para, pos):
            split_positions.append(pos)

    if not split_positions:
        return [para]

    # Build parts by splitting just before each position.
    parts: list[str] = []
    prev = 0
    for pos in split_positions:
        parts.append(para[prev:pos])
        prev = pos
    parts.append(para[prev:])
    return parts


def _at_line_start(text: str, pos: int) -> bool:
    """Return True if *pos* is at the start of a line (preceded by newline)."""
    if pos == 0:
        return True
    preceding = text[:pos].rstrip(" \t")
    return bool(preceding) and preceding[-1] == "\n"


def _detect_code(text: str) -> bool:
    """Return True if *text* looks like it contains code."""
    return bool(
        _CODE_FENCE_RE.search(text)
        or _INDENTED_CODE_RE.search(text)
        or _CODE_KEYWORD_RE.search(text)
    )


def _detect_list(text: str) -> bool:
    """Return True if *text* is primarily a list (minimal prose)."""
    lines = [l for l in text.splitlines() if l.strip()]
    if not lines:
        return False
    bullet_count = sum(1 for l in lines if _BULLET_RE.match(l) or _NUMBERED_RE.match(l))
    # Consider it a list if more than half the non-empty lines are list items
    # and there are at least 2 items.
    return bullet_count >= 2 and bullet_count / len(lines) > 0.5


def _extract_conclusion(text: str) -> str | None:
    """Return the sentence containing a conclusion marker, or None."""
    for pat in _CONCLUSION_PATTERNS:
        m = pat.search(text)
        if m:
            # Extract the sentence containing the match.
            # Naive sentence boundary: find surrounding ". " or start/end of text.
            start = text.rfind(". ", 0, m.start())
            start = start + 2 if start != -1 else 0
            end = text.find(". ", m.end())
            end = end + 1 if end != -1 else len(text)
            return text[start:end].strip()
    return None


def _merge_short_fragments(fragments: list[str]) -> list[str]:
    """Merge fragments shorter than _MIN_STEP_LEN into the following fragment.

    This reduces spurious splits where a shift marker appeared in the middle
    of a thought rather than at a genuine semantic boundary.
    """
    if not fragments:
        return fragments

    merged: list[str] = []
    pending = ""

    for frag in fragments:
        combined = (pending + " " + frag).strip() if pending else frag.strip()
        if len(pending.strip()) < _MIN_STEP_LEN and pending:
            # Pending fragment is too short — keep accumulating.
            pending = combined
        else:
            if pending:
                merged.append(pending)
            pending = frag.strip()

    # Flush remaining
    if pending:
        # If the last fragment is short, merge it back into the previous step.
        if merged and len(pending) < _MIN_STEP_LEN:
            merged[-1] = (merged[-1] + " " + pending).strip()
        else:
            merged.append(pending)

    return merged


class Qwen3ThinkParser:
    """Parser for Qwen 3 think-block reasoning text.

    Splits the raw text from a <think>...</think> block into discrete reasoning
    steps using:
    1. Paragraph boundaries (double newlines)
    2. Semantic shift markers (discourse connectives signalling direction change)

    Ambiguous content (code, lists) is flagged automatically.
    Tentative conclusions are extracted via pattern matching.

    Adding support for a different model's reasoning format requires only
    implementing a new class with a parse() method — no changes to schema or
    writer are needed.
    """

    def parse(self, reasoning_text: str) -> list[dict]:
        """Parse *reasoning_text* into an ordered list of step dicts."""
        text = reasoning_text.strip()
        if not text:
            return []

        # 1. Split into candidate fragments
        fragments = _split_on_markers(text)

        # 2. Filter empty fragments
        fragments = [f.strip() for f in fragments if f.strip()]

        # 3. Merge overly short fragments
        fragments = _merge_short_fragments(fragments)

        # 4. Annotate each fragment
        steps: list[dict] = []
        for frag in fragments:
            if not frag:
                continue
            has_code = _detect_code(frag)
            is_list = _detect_list(frag)
            steps.append(
                {
                    "raw_text": frag,
                    "contains_code": has_code,
                    "is_ambiguous": has_code or is_list,
                    "tentative_conclusion": _extract_conclusion(frag),
                }
            )

        return steps
