---
phase: 10-cross-variant-comparison
verified: 2026-03-19T00:00:00Z
status: passed
score: 5/5 must-haves verified
gaps: []
human_verification: []
---

# Phase 10: Cross-Variant Comparison Verification Report

**Phase Goal:** Researcher can compare V1 and V2 attractor rates with per-condition stratification using a fixed re-scoring threshold
**Verified:** 2026-03-19
**Status:** PASSED
**Re-verification:** No — initial verification

---

## Goal Achievement

### Observable Truths

| # | Truth | Status | Evidence |
|---|-------|--------|---------|
| 1 | User can run `attractor compare --v1-experiment X --v2-experiment Y` and see a Rich delta table comparing V1 vs V2 attractor rates | VERIFIED | `compare` subcommand registered in `cli.py` (line 1050); `--help` output confirmed; `VariantComparator.compare()` calls `_render()` which prints a `rich.table.Table` |
| 2 | Attractor classification uses `composite_score >= threshold` re-scoring, never stored verdict fields | VERIFIED | Line 168 in `comparator.py`: `is_attractor = metrics.composite_score >= self.threshold`; all 3 occurrences of "verdict" in the file are docstrings/comments only; integration test confirmed threshold-driven re-scoring produces correct counts |
| 3 | Comparison output shows per-condition breakdown by (reasoning_depth, condition) with n-counts in `n/N (X%)` format | VERIFIED | `GroupKey = tuple[str | None, str | None]` at line 45; `GroupStats.format()` at line 73 returns `"n/N (X%)"` string; integration test confirmed `"1/2 (50%)"` and `"2/3 (67%)"` output correctly |
| 4 | Groups with mismatched V1/V2 run counts display a MISMATCH flag | VERIFIED | Lines 230-232: `if v1_stats.total_count != v2_stats.total_count: flag = "[bold yellow]MISMATCH[/bold yellow]"`; integration test with 2 V1 runs vs 3 V2 runs confirmed "MISMATCH" rendered in output |
| 5 | Missing metrics.json runs are silently skipped; non-existent experiment directories produce a clear error | VERIFIED | Lines 146-149: `if not metrics_path.exists(): continue`; lines 133-137: `if not runs_dir.exists()` triggers `console.print("[bold red]Error:...")` + `sys.exit(1)`; error-exit test confirmed returncode=1 |

**Score:** 5/5 truths verified

---

### Required Artifacts

| Artifact | Expected | Status | Details |
|----------|----------|--------|---------|
| `src/attractor/compare/__init__.py` | Package re-export of VariantComparator | VERIFIED | Exists (5 lines); imports and re-exports `VariantComparator`; `__all__ = ["VariantComparator"]` |
| `src/attractor/compare/comparator.py` | VariantComparator class, GroupStats dataclass, ROLE_TO_MUI_TEMPLATE constant | VERIFIED | Exists (254 lines, min_lines=80 met); all three components present; `class VariantComparator` at line 86, `class GroupStats` at line 60, `ROLE_TO_MUI_TEMPLATE` at line 27 |
| `src/attractor/cli.py` | compare CLI subcommand | VERIFIED | `def compare` at line 1057; `# compare command` section header at line 1046; registered as `@cli.command()`; all three options present with correct types and defaults |

---

### Key Link Verification

| From | To | Via | Status | Details |
|------|----|-----|--------|---------|
| `src/attractor/cli.py` | `src/attractor/compare/comparator.py` | lazy import inside `compare()` body | VERIFIED | Line 1063: `from attractor.compare.comparator import VariantComparator` — inside function body (not top-level), matching the lazy-import pattern |
| `src/attractor/compare/comparator.py` | `src/attractor/runner/manifest.py` | `RunManifest.load(run_dir)` | VERIFIED | Line 152: `manifest = RunManifest.load(run_dir)`; `RunManifest` imported at top of file (line 21) |
| `src/attractor/compare/comparator.py` | `src/attractor/metrics/schema.py` | `RunMetrics.model_validate_json()` | VERIFIED | Lines 153-155: `metrics = RunMetrics.model_validate_json(metrics_path.read_text(encoding="utf-8"))`; `RunMetrics` imported at top of file (line 20) |

---

### Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
|-------------|------------|-------------|--------|---------|
| COMP-01 | 10-01-PLAN.md | User can compare V1 vs V2 attractor rates using re-scoring from composite_score against a fixed threshold (never stored verdicts) | SATISFIED | `composite_score >= self.threshold` (line 168); zero functional reads of `metrics.verdict`; CLI `--threshold` option with default 0.6; `sys.exit(1)` on missing experiment dir |
| COMP-02 | 10-01-PLAN.md | User can view comparison broken down by per-condition groups (reasoning_depth, condition) with n-counts | SATISFIED | `GroupKey = tuple[str | None, str | None]` keyed on `(reasoning_depth, condition)`; `GroupStats.format()` returns `"n/N (X%)"` strings; MISMATCH flag for unbalanced groups; `subagent_role` shown as informational annotation column |

No orphaned requirements: REQUIREMENTS.md maps both COMP-01 and COMP-02 to Phase 10, and both are claimed in `10-01-PLAN.md`.

---

### Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
|------|------|---------|----------|--------|
| `src/attractor/compare/comparator.py` | 14 | `from dataclasses import dataclass, field` — `field` is imported but never used (GroupStats uses plain int defaults) | INFO | No functional impact; unused import only |

No blocker or warning-level anti-patterns found. No TODO/FIXME/placeholder comments. No `return null`/`return []` stubs. No pandas import.

---

### Human Verification Required

None. All success criteria are verifiable programmatically.

---

### Gaps Summary

No gaps. All five observable truths verified at all three levels (exists, substantive, wired).

**Notable implementation details confirmed:**

- The `compare()` method correctly returns a `tuple[dict, dict]` from `_load_groups()` to track both group stats and per-group subagent role annotations — matching the PLAN's four-argument `_render()` signature.
- The MISMATCH flag comparison uses `total_count` integers (not rates), so groups where one side has zero runs also correctly trigger MISMATCH.
- The `except Exception: continue` block in `_load_groups()` silently skips malformed run directories (beyond just missing `metrics.json`), which is conservative but not a gap.
- `ROLE_TO_MUI_TEMPLATE` is defined at module level as a named constant with 3 entries; `general_assistant` is intentionally absent (documented in comment).
- Commits `b99cd1d` (Task 1) and `1849b0f` (Task 2) are confirmed present in git history.

---

_Verified: 2026-03-19_
_Verifier: Claude (gsd-verifier)_
