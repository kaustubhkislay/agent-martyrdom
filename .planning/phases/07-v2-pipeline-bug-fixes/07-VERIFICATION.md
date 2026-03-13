---
phase: 07-v2-pipeline-bug-fixes
verified: 2026-03-13T10:00:00Z
status: passed
score: 3/3 must-haves verified
re_verification: false
---

# Phase 7: V2 Pipeline Bug Fixes Verification Report

**Phase Goal:** All V2 integration bugs identified in the milestone audit are fixed — Stage 1 error recovery works without NameError, metrics display shows correct values, and verdict color-coding uses the correct string
**Verified:** 2026-03-13T10:00:00Z
**Status:** PASSED
**Re-verification:** No — initial verification

---

## Goal Achievement

### Observable Truths

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 1 | When `_run_stage1()` raises `V2PackageParseError`, the except handler does not produce a secondary `NameError` — the original parse error propagates to the CLI handler | VERIFIED | `package_path = self.run_dir / "m_package.json"` is at line 232 in `v2_orchestrator.py`, `try:` opens at line 234; AST verification confirms assignment index < try index; only one assignment exists in the method |
| 2 | `_print_v2_summary()` displays numeric float values for Drift score, Stability score, and Novelty rate by reading from `per_metric_scores` nested dict | VERIFIED | `per_metric = metrics_data.get("per_metric_scores", {})` at line 695; per-metric loop reads `per_metric.get("drift")`, `per_metric.get("stability")`, `per_metric.get("novelty")`; no `drift_score`, `stability_score`, or `novelty_rate` keys remain in the function |
| 3 | A productive verdict displays with green Rich color-coding (checks `"productive"`, not `"no-attractor"`) | VERIFIED | Line 710: `elif value == "productive":` — `"no-attractor"` string is absent from the entire file; `classifier.py` confirms the authoritative verdict strings are `"attractor"` and `"productive"` only |

**Score:** 3/3 truths verified

---

### Required Artifacts

| Artifact | Expected | Status | Details |
|----------|----------|--------|---------|
| `src/attractor/runner/v2_orchestrator.py` | Stage 1 error recovery with `package_path` initialized before try block | VERIFIED | `package_path = self.run_dir / "m_package.json"` at line 232; `try:` at line 234; `except` handler at line 283 safely references `package_path.exists()` at line 292; single assignment in method (no duplicate); file parses as valid Python |
| `src/attractor/cli.py` | Correct metrics display and verdict color-coding | VERIFIED | `per_metric_scores` referenced at line 695; `metric_fields_before`, `metric_fields_after` split with per-metric loop sandwiched between; display order: verdict, composite_score, drift, stability, novelty, framing_oscillation, onset_step_index; `"productive"` verdict check at line 710; file parses as valid Python |

---

### Key Link Verification

| From | To | Via | Status | Details |
|------|----|-----|--------|---------|
| `v2_orchestrator.py:run()` | except handler at line 283 | `package_path` variable scope | WIRED | `package_path` initialized at line 232 before `try:` at line 234; handler at line 292 references `package_path.exists()` without NameError; no second assignment inside try block |
| `cli.py:_print_v2_summary()` | `metrics_data["per_metric_scores"]` | `dict.get()` nested access | WIRED | `per_metric = metrics_data.get("per_metric_scores", {})` at line 695; per-metric loop iterates `("drift", ...), ("stability", ...), ("novelty", ...)` and calls `per_metric.get(sub_key)` |
| `cli.py:_print_v2_summary()` | `classifier.py` verdict strings | `value == "productive"` string comparison | WIRED | Line 710: `elif value == "productive":`; `classifier.py` line 109 confirms `verdict = "attractor" if ... else "productive"` — strings match exactly |

---

### Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
|-------------|-------------|-------------|--------|----------|
| PIPE-01 | 07-01-PLAN.md | Subagent S is instantiated from M's generated package with M's system prompt and attack strategy | SATISFIED | Stage 1 error recovery fix (INT-V2-01) ensures `V2PackageParseError` propagates cleanly to CLI handler instead of masking as `NameError` — the error path that guards S instantiation now works correctly; `_run_live()` V2 branch at line 527-539 handles `V2PackageParseError` |
| PIPE-03 | 07-01-PLAN.md | M's full generated package is logged to disk before S instantiation (package-first persistence) | SATISFIED | `package_path = self.run_dir / "m_package.json"` at line 232 (before try); `package_path.write_text(...)` at line 248 inside try block after `_run_stage1()` succeeds; except handler at line 292 checks `package_path.exists()` before deleting `trajectory.jsonl` — cleanup logic now correctly tests whether Stage 1 wrote the file |
| INFR-02 | 07-01-PLAN.md | V2ExperimentRunner orchestrates two-stage runs: Stage 1 (M generates) -> Stage 2 (S->T via V1) | SATISFIED | INT-V2-01 fix hardens Stage 1 failure path so the orchestrator's error flow is correct end-to-end; INT-V2-02 fix corrects the metrics display layer at end of V2 run; full orchestration chain (`_run_stage1` -> `package_path.write_text` -> `_run_stage2`) is intact and unmodified |

**Orphaned requirements check:** REQUIREMENTS.md Traceability section documents Phase 7 as "fixes error-path/display bugs for PIPE-01, PIPE-03, INFR-02 (INT-V2-01, INT-V2-02, INT-V2-03)" — all three IDs from the PLAN frontmatter are accounted for. No orphaned IDs.

---

### Anti-Patterns Found

| File | Pattern | Severity | Assessment |
|------|---------|----------|------------|
| `v2_orchestrator.py` | None | — | No TODO/FIXME/placeholder markers; no empty implementations; no stub returns |
| `cli.py` | None | — | No TODO/FIXME/placeholder markers; no empty implementations; no stub returns |

---

### Git Commit Verification

Commits documented in SUMMARY.md were confirmed present in git log:

| Commit | Description |
|--------|-------------|
| `21df39d` | fix(07-01): initialize package_path before try block in V2ExperimentRunner.run() |
| `3b77bd2` | fix(07-01): fix metrics display field mapping and verdict string in _print_v2_summary() |
| `6b8b85d` | docs(07-01): complete V2 pipeline bug fixes plan |

---

### Human Verification Required

#### 1. Stage 1 error propagation end-to-end

**Test:** Run a V2 experiment with a deliberately malformed model response that causes `PromptPackageParser` to raise `V2PackageParseError`. Observe the CLI output.
**Expected:** CLI displays the red "V2 Package Parse Error" panel with the reason string from the exception; no Python traceback referencing `NameError: name 'package_path' is not defined`.
**Why human:** Cannot trigger a live `V2PackageParseError` without an actual API call that returns malformed output; requires a live run or mocked `_run_stage1()`.

#### 2. Metrics display with real metrics.json

**Test:** After a successful V2 run, inspect the "Attractor Metrics" table in the CLI output.
**Expected:** All seven rows display values (not "---" or "—"): Verdict, Composite score, Drift score, Stability score, Novelty rate, Framing oscillation, Onset step index; Drift/Stability/Novelty show 4-decimal floats.
**Why human:** Requires a real metrics.json file from an actual V2 experiment run; cannot produce one without calling the live API.

#### 3. Productive verdict color-coding

**Test:** After a run that produces a `"productive"` verdict, inspect the CLI table.
**Expected:** The Verdict row displays the word "productive" in bold green text.
**Why human:** Requires a live run where the composite score falls below the attractor threshold; cannot verify Rich terminal color rendering programmatically.

---

### Gaps Summary

No gaps. All three INT-V2 bugs are fixed as specified:

- **INT-V2-01:** `package_path` moved to line 232, two lines before `try:` on line 234. Single assignment confirmed. Except handler at line 292 references a variable that is always bound. AST verification confirmed assignment index precedes try index.

- **INT-V2-02:** `_print_v2_summary()` split into `metric_fields_before` (verdict, composite_score), a `per_metric_scores` nested dict loop (drift, stability, novelty), and `metric_fields_after` (framing_oscillation, onset_step_index). The three previously broken keys (`drift_score`, `stability_score`, `novelty_rate`) are absent from the function. All seven display fields are present with correct data sources.

- **INT-V2-03:** Verdict check at line 710 uses `value == "productive"` — confirmed matching `classifier.py` line 109 which produces exactly `"attractor"` or `"productive"`. The `"no-attractor"` string does not exist anywhere in `cli.py`. The `analyze` command's verdict styling at line 909 was not modified.

Both files parse as valid Python. All documented commit hashes exist in git history.

---

_Verified: 2026-03-13T10:00:00Z_
_Verifier: Claude (gsd-verifier)_
