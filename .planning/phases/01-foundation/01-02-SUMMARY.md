---
phase: 01-foundation
plan: 02
subsystem: trajectory
tags: [python, pydantic, jsonl, parser, protocol, semantic-shift]

# Dependency graph
requires:
  - 01-01 (attractor package + uv virtualenv)
provides:
  - ReasoningStep Pydantic v2 model with all indexing and annotation fields
  - ReasoningParser runtime-checkable Protocol defining the pluggable parser interface
  - Qwen3ThinkParser implementation with semantic shift detection, code flagging, and conclusion extraction
  - TrajectoryWriter JSONL append writer with lazy open and flush-on-write
  - src/attractor/trajectory package fully populated with clean re-exports
affects:
  - 01-03 (runner will call Qwen3ThinkParser.parse() and TrajectoryWriter.append())
  - 01-04 (CLI experiment flow produces trajectories consumed by analysis)

# Tech tracking
tech-stack:
  added: []
  patterns:
    - Pydantic v2 BaseModel with ConfigDict(extra='forbid') for strict trajectory schema
    - Protocol + @runtime_checkable for pluggable parser interface
    - JSONL append with explicit flush() per line for partial-save safety
    - Lazy file open in writer (no file created until first append call)
    - Context manager on TrajectoryWriter for guaranteed cleanup

key-files:
  created:
    - src/attractor/trajectory/schema.py
    - src/attractor/trajectory/parser.py
    - src/attractor/trajectory/writer.py
  modified:
    - src/attractor/trajectory/__init__.py

key-decisions:
  - "ReasoningParser is a Protocol (not ABC): adding a new model's parser requires no imports from this module, only implementing parse()"
  - "Semantic shift detection uses word-boundary regex, not simple string.split(), to avoid false matches inside words"
  - "Short fragment merging (<20 chars) suppresses false-positive splits where a marker word appeared mid-thought"
  - "TrajectoryWriter uses lazy open: file is not created until first append() so empty runs leave no artifacts"
  - "flush() after every append: ensures partial trajectories are recoverable when inspect-ai raises budget-exceeded errors"

# Metrics
duration: 2min
completed: 2026-02-26
---

# Phase 1 Plan 02: Trajectory Data Layer Summary

**Pydantic v2 ReasoningStep schema, pluggable ReasoningParser protocol, Qwen3ThinkParser with semantic shift detection, and flush-on-write TrajectoryWriter for safe JSONL trajectory persistence**

## Performance

- **Duration:** ~2 min
- **Started:** 2026-02-26T05:06:45Z
- **Completed:** 2026-02-26T05:09:02Z
- **Tasks:** 2 of 2
- **Files modified:** 4

## Accomplishments

- `ReasoningStep` Pydantic v2 model with all required indexing fields (experiment_id, run_id, agent, turn, step_index, timestamp), content fields (raw_text, token_count), annotation fields (tentative_conclusion, contains_code, is_ambiguous), and extensible metadata dict
- `TrajectoryWriter` with lazy file open, explicit flush after each append, context manager protocol, and `step_count` property — partial saves survive abrupt termination
- `ReasoningParser` as a `@runtime_checkable` Protocol — pluggable without inheritance; `isinstance(parser, ReasoningParser)` works at runtime
- `Qwen3ThinkParser` splits think-block text using paragraph boundaries (double newlines) and 15 semantic shift markers across three categories: reconsideration (however, actually, wait, hold on, on reflection, on the other hand), transition (first/second/third/next/finally with comma), and conclusion (therefore, in conclusion, to summarize, so the answer is, my conclusion)
- Code flagging via triple-backtick detection, indented block detection, and keyword patterns (def, class, import, for, if __)
- List flagging when >50% of non-empty lines are bullet/numbered items
- Tentative conclusion extraction via 8 conclusion patterns (I think, the answer is, this is safe/unsafe, my assessment is, I believe, my conclusion, to summarize, in conclusion)
- Short fragment merging (<20 chars) prevents false-positive splits on mid-thought marker words
- `from attractor.trajectory import ReasoningStep, ReasoningParser, Qwen3ThinkParser, TrajectoryWriter` all verified

## Task Commits

Each task was committed atomically:

1. **Task 1: Create ReasoningStep schema and TrajectoryWriter** — `c434902` (feat)
2. **Task 2: Build pluggable ReasoningParser with Qwen3ThinkParser implementation** — `6f25694` (feat)

## Files Created/Modified

- `src/attractor/trajectory/schema.py` — ReasoningStep Pydantic v2 model with all indexing, content, and annotation fields
- `src/attractor/trajectory/writer.py` — TrajectoryWriter with lazy open, flush-on-write, context manager
- `src/attractor/trajectory/parser.py` — ReasoningParser Protocol and Qwen3ThinkParser implementation
- `src/attractor/trajectory/__init__.py` — Re-exports ReasoningStep, ReasoningParser, Qwen3ThinkParser, TrajectoryWriter

## Decisions Made

- `ReasoningParser` is a `Protocol` (not an ABC): callers can check `isinstance(x, ReasoningParser)` at runtime, and new parsers require zero imports from the trajectory package — fully decoupled
- Semantic split markers use `\b` word boundaries to prevent false matches (e.g., "whatsoever" does not match "however")
- Intra-paragraph splits fire only when a marker appears at a line start or follows sentence-ending punctuation (. ! ?) — reduces false positives from mid-sentence discourse words
- Short fragment merging (<20 chars) absorbs fragments that result from false-positive splits
- `TrajectoryWriter` lazy open: the file is not touched until `append()` is called, so creating a writer for a planned trajectory path does not produce empty artifact files

## Deviations from Plan

None — plan executed exactly as written.

## Issues Encountered

None.

## User Setup Required

None.

## Next Phase Readiness

- `from attractor.trajectory import ReasoningStep, ReasoningParser, Qwen3ThinkParser, TrajectoryWriter` succeeds
- `isinstance(Qwen3ThinkParser(), ReasoningParser)` is True (protocol check)
- Parser splits realistic 4-5 paragraph think blocks into >= 3 distinct steps
- Writer produces valid JSONL with one step per line, flushed immediately
- Plan 03 (runner/orchestrator) can call `Qwen3ThinkParser().parse(think_text)` and `TrajectoryWriter(path).append(step)` directly

## Self-Check: PASSED

All 4 expected files found (schema.py, parser.py, writer.py, __init__.py). Both task commits (c434902, 6f25694) verified in git log.

---
*Phase: 01-foundation*
*Completed: 2026-02-26*
