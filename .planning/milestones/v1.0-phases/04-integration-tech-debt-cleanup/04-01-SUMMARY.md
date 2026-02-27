---
phase: 04-integration-tech-debt-cleanup
plan: 01
subsystem: infra
tags: [cli, dotenv, logging, pydantic, sklearn, pyproject, uv]

# Dependency graph
requires:
  - phase: 03-measurement
    provides: MetricsComputer with framing_oscillation call site
  - phase: 02-variant-1-pipeline
    provides: ExperimentConfig with variant/prompt fields
  - phase: 01-foundation
    provides: cli.py entry point structure, ExperimentConfig schema
provides:
  - load_dotenv() at CLI entry so .env API keys load before any subcommand runs
  - config.seed propagated to PCA/GaussianMixture random_state in framing_oscillation
  - UserWarning emitted when prompt field set but unused under variant v1
  - Malformed JSONL lines produce logger.warning instead of silent pass
  - tenacity removed from dependency tree
  - Duplicate imports cleaned from analyze() command
affects: [all future phases using CLI, experiments requiring reproducible random_state]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - load_dotenv() in Click group callback (not module level) for test-isolation safety
    - ExperimentConfig.model_fields["prompt"].default reference to avoid hardcoded default strings
    - logging.getLogger(__name__) at module level with logger.warning for parse errors
    - random_state as explicit parameter with backward-compatible default=42

key-files:
  created: []
  modified:
    - src/attractor/cli.py
    - src/attractor/metrics/oscillation.py
    - src/attractor/metrics/computer.py
    - pyproject.toml
    - uv.lock

key-decisions:
  - "load_dotenv() placed in cli() group callback body (not module level) — avoids test-isolation issues from premature .env loading"
  - "Prompt unused warning uses ExperimentConfig.model_fields['prompt'].default instead of hardcoded string — stays correct if schema default ever changes"
  - "framing_oscillation() random_state defaults to 42 for backward compatibility — existing direct callers unaffected"

patterns-established:
  - "Pattern: Use ExperimentConfig.model_fields[field].default for default comparisons, not hardcoded literals"
  - "Pattern: Place load_dotenv() in Click group callback, not at import time, to preserve test isolation"

requirements-completed: [INFRA-02, INFRA-03, AGENT-03]

# Metrics
duration: 6min
completed: 2026-02-27
---

# Phase 4 Plan 1: Integration & Tech Debt Cleanup Summary

**Six v1.0 audit items resolved: .env loading at CLI entry, config.seed propagated to GMM/PCA random_state, prompt-unused warning for v1 variant, JSONL parse errors logged, duplicate imports removed, tenacity dependency eliminated**

## Performance

- **Duration:** 6 min
- **Started:** 2026-02-27T01:26:26Z
- **Completed:** 2026-02-27T01:32:00Z
- **Tasks:** 2
- **Files modified:** 5

## Accomplishments
- INT-01: `load_dotenv()` called in `cli()` group callback — .env API keys available before any subcommand accesses `OPENROUTER_API_KEY`
- INT-02: `framing_oscillation()` now accepts `random_state: int = 42`; `MetricsComputer.compute()` passes `config.seed` ensuring reproducible PCA/GMM across all runs
- INT-03: `warnings.warn(UserWarning)` emitted when `prompt` field is set but variant is `v1` — researcher gets actionable message at run time
- Tech debt: Malformed JSONL lines in `analyze` command now emit `logger.warning(path, exc)` instead of being silently swallowed
- Tech debt: Duplicate `from attractor.config import ...` and `from attractor.config.loader import find_defaults_yaml` removed from inside `analyze()` body; unused `ValidationError as _VE` import also removed
- Tech debt: `tenacity>=8.0` removed from `pyproject.toml`; `uv.lock` regenerated (123 packages resolved)

## Task Commits

Each task was committed atomically:

1. **Task 1: Fix cli.py — load_dotenv, prompt warning, duplicate imports, JSONL logging** — `cfe1156` (fix)
2. **Task 2: Propagate config.seed to oscillation random_state and remove tenacity** — `e8f1d79` (fix)

## Files Created/Modified
- `src/attractor/cli.py` — Added `json`, `logging`, `warnings`, `load_dotenv` imports; `logger = logging.getLogger(__name__)`; `load_dotenv()` in `cli()` callback; prompt unused warning in `run()`; removed duplicate `analyze()` imports and `ValidationError as _VE`; JSONL `logger.warning` replacing silent pass
- `src/attractor/metrics/oscillation.py` — Added `random_state: int = 42` parameter to `framing_oscillation()`; replaced all three hardcoded `random_state=42` in PCA/GaussianMixture calls
- `src/attractor/metrics/computer.py` — Changed `framing_oscillation(embeddings)` to `framing_oscillation(embeddings, random_state=config.seed)`
- `pyproject.toml` — Removed `"tenacity>=8.0"` from dependencies
- `uv.lock` — Regenerated after tenacity removal

## Decisions Made
- `load_dotenv()` placed in the `cli()` Click group callback body (not at module import time) to preserve test isolation — importing `attractor.cli` in tests does not trigger `.env` loading
- Prompt unused warning references `ExperimentConfig.model_fields["prompt"].default` rather than a hardcoded string so the comparison stays correct if the schema default is ever updated
- `framing_oscillation()` random_state parameter defaults to `42` (backward compatibility) — existing callers that don't pass the argument continue to produce identical results

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered
- `inspect.getsource(cli)` fails on the Click Group wrapper object (not a Python function); the plan verification script included this check but it's not executable. Used direct file-source assertion checks instead. All semantic requirements verified successfully.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness
- All six v1.0 milestone audit items resolved; codebase is clean for v1.0 milestone
- No known blockers for future phases
- `tenacity` dependency removed; if retry logic is needed later, add back explicitly

---
*Phase: 04-integration-tech-debt-cleanup*
*Completed: 2026-02-27*
