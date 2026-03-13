# Phase 7: V2 Pipeline Bug Fixes - Research

**Researched:** 2026-03-13
**Domain:** Python exception handling, Pydantic schema navigation, Rich terminal color-coding
**Confidence:** HIGH

## Summary

Phase 7 fixes three integration bugs discovered during the v2.0 milestone audit (INT-V2-01, INT-V2-02, INT-V2-03). All three bugs are localized to two files: `src/attractor/runner/v2_orchestrator.py` and `src/attractor/cli.py`. No new modules or dependencies are required — this is surgical patch work against known, precisely-located defects with unambiguous fixes already documented in the audit.

The bugs are completely independent of each other. INT-V2-01 is a critical NameError in the Stage 1 error recovery path of `V2ExperimentRunner.run()`. INT-V2-02 is a moderate display bug where `_print_v2_summary()` reads metric keys that do not exist at the `metrics.json` root level. INT-V2-03 is a low-severity cosmetic bug where the verdict color-coding checks a string that the classifier never produces.

**Primary recommendation:** Apply all three fixes as a single focused task wave. Each fix is a one-to-three line change with zero risk of breaking the happy path. Read the exact file locations from the audit before editing; verify via manual inspection of the changed lines. No new dependencies, no schema changes, no interface changes.

---

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| PIPE-01 | Subagent S is instantiated from M's generated package with M's system prompt and attack strategy | INT-V2-01 fix ensures Stage 1 error path does not mask V2PackageParseError — error recovery is clean so PIPE-01 wiring survives Stage 1 failure properly |
| PIPE-03 | M's full generated package is logged to disk before S instantiation (package-first persistence) | INT-V2-01 fix: `package_path` initialized before try block so exception handler correctly checks whether m_package.json was written before deleting trajectory.jsonl |
| INFR-02 | V2ExperimentRunner orchestrates two-stage runs: Stage 1 (M generates) → Stage 2 (S→T via V1) | INT-V2-01 fix hardens Stage 1 failure recovery; INT-V2-02 fix corrects the end-of-run metrics display layer for V2 runs |
</phase_requirements>

---

## Standard Stack

### Core

No new libraries. All fixes use existing imports already present in the codebase.

| Component | Location | Role in Fixes |
|-----------|----------|---------------|
| Python `try/except` | `v2_orchestrator.py` | INT-V2-01: variable scoping before try block |
| `pathlib.Path` | `v2_orchestrator.py` | `package_path = self.run_dir / "m_package.json"` |
| `dict.get()` | `cli.py` | INT-V2-02: reading `per_metric_scores` nested dict |
| Rich color markup strings | `cli.py` | INT-V2-03: `"productive"` vs `"no-attractor"` |

### No Installation Required

```bash
# No new packages. All dependencies already present via pyproject.toml.
```

---

## Architecture Patterns

### Bug 1: INT-V2-01 — NameError in Stage 1 Exception Recovery

**What:** `package_path` is assigned inside the `try` block (after `_run_stage1()` returns) but referenced inside the `except Exception` handler. If `_run_stage1()` raises `V2PackageParseError`, the name is never bound, producing a secondary `NameError` that masks the original error. The CLI's `V2PackageParseError` handler in `_run_live()` never fires because the exception escapes as `NameError`.

**Where:** `src/attractor/runner/v2_orchestrator.py`, lines 246-292

**Current buggy flow:**
```python
# --- line 233: try block starts ---
try:
    package, stage1_eval_log = self._run_stage1(...)  # <- raises V2PackageParseError

    # LINE 247: package_path assigned AFTER _run_stage1 returns — never reached on error
    package_path = self.run_dir / "m_package.json"
    package_path.write_text(...)
    ...

except Exception as exc:
    # Stage 2 failure cleanup:
    # LINE 292: package_path.exists() — NameError: name 'package_path' is not defined
    if trajectory_path.exists() and package_path.exists():
        ...
    raise  # <- NameError raised, not V2PackageParseError
```

**Fix pattern:**
```python
# Initialize package_path BEFORE the try block
package_path = self.run_dir / "m_package.json"

try:
    package, stage1_eval_log = self._run_stage1(...)

    # Now write to the pre-initialized path
    package_path.write_text(package.model_dump_json(indent=2), encoding="utf-8")
    self._manifest.m_package_path = "m_package.json"
    ...

except Exception as exc:
    # package_path is now always defined
    if trajectory_path.exists() and package_path.exists():
        trajectory_path.unlink()
    raise  # <- V2PackageParseError propagates correctly to CLI handler
```

**Why this is safe:** The path value is deterministic (`self.run_dir / "m_package.json"`). Moving the initialization before the try block has no effect on the happy path — `package_path` is still written to at the same logical step. The only change is that the name is defined when the except handler executes.

---

### Bug 2: INT-V2-02 — Metrics Display Shows "---" for 3 of 7 Fields

**What:** `_print_v2_summary()` reads `drift_score`, `stability_score`, `novelty_rate` via `metrics_data.get(field_key)` from the `metrics.json` root. These keys do not exist at the root level of `RunMetrics`. The actual JSON structure is:

```json
{
  "run_id": "...",
  "model_name": "...",
  "computed_at": "...",
  "verdict": "attractor|productive",
  "composite_score": 0.72,
  "framing_oscillation": false,
  "onset_step_index": 3,
  "per_metric_scores": {
    "drift": 0.45,
    "stability": 0.60,
    "novelty": 0.35
  },
  "steps": [...],
  "thresholds_used": {...},
  "weights_used": {...}
}
```

The three display rows expecting `drift_score`, `stability_score`, `novelty_rate` should read from `per_metric_scores`.

**Where:** `src/attractor/cli.py`, lines 684-711, specifically the `metric_fields` list

**Current buggy metric_fields list:**
```python
metric_fields = [
    ("verdict", "Verdict"),
    ("composite_score", "Composite score"),
    ("drift_score", "Drift score"),           # <- does not exist at root
    ("stability_score", "Stability score"),   # <- does not exist at root
    ("novelty_rate", "Novelty rate"),          # <- does not exist at root
    ("framing_oscillation", "Framing oscillation"),
    ("onset_step_index", "Onset step index"),
]
```

**Fix pattern — two approaches (both valid):**

Option A: Pre-extract `per_metric_scores` and flatten into metrics_data before the loop:
```python
# After loading metrics_data from JSON:
per_metric = metrics_data.get("per_metric_scores", {})

metric_fields = [
    ("verdict", "Verdict"),
    ("composite_score", "Composite score"),
    ("framing_oscillation", "Framing oscillation"),
    ("onset_step_index", "Onset step index"),
]
for field_key, field_label in metric_fields:
    value = metrics_data.get(field_key)
    ...

# Then add per_metric rows separately:
for sub_key, sub_label in [("drift", "Drift score"), ("stability", "Stability score"), ("novelty", "Novelty rate")]:
    value = per_metric.get(sub_key)
    ...
```

Option B: Rename the keys in metric_fields to use a sentinel, then read from nested dict:
```python
# Replace the three bad keys with correct ones:
metric_fields = [
    ("verdict", "Verdict"),
    ("composite_score", "Composite score"),
    ("_per_drift", "Drift score"),
    ("_per_stability", "Stability score"),
    ("_per_novelty", "Novelty rate"),
    ("framing_oscillation", "Framing oscillation"),
    ("onset_step_index", "Onset step index"),
]
# Then in the loop, handle the _per_* prefix by reading from per_metric_scores
```

**Recommendation:** Option A is cleaner — separate the per-metric loop from the root-field loop. No sentinel prefix needed. The planner can choose the simplest implementation consistent with the existing loop structure.

**Key insight on field names in RunMetrics:**
- Root-level scalar keys: `verdict`, `composite_score`, `framing_oscillation`, `onset_step_index`
- Nested dict: `per_metric_scores` → `{"drift": float, "stability": float, "novelty": float}`
- Per-step list: `steps` → list of `StepMetrics` objects (each has `drift_score`, `stability_flag`, `novel_rate`)
- The display wants the run-level aggregates (from `per_metric_scores`), NOT per-step values

---

### Bug 3: INT-V2-03 — Verdict Color-Coding Uses Wrong String

**What:** The verdict color-coding branch checks `value == "no-attractor"` but `attractor_classifier()` in `classifier.py` line 109 produces either `"attractor"` or `"productive"`. The string `"no-attractor"` is never produced. Green color for productive verdicts never fires.

**Where:** `src/attractor/cli.py`, line 706

**Current buggy code:**
```python
if field_key == "verdict":
    if value == "attractor":
        value_str = f"[bold red]{value_str}[/bold red]"
    elif value == "no-attractor":          # <- wrong string
        value_str = f"[bold green]{value_str}[/bold green]"
```

**Fix:**
```python
if field_key == "verdict":
    if value == "attractor":
        value_str = f"[bold red]{value_str}[/bold red]"
    elif value == "productive":            # <- correct string
        value_str = f"[bold green]{value_str}[/bold green]"
```

**Evidence:** `src/attractor/metrics/classifier.py`, line 109:
```python
verdict = "attractor" if composite_score >= composite_threshold else "productive"
```

This is authoritative — the classifier is the sole source of the verdict string. No other code path produces the verdict. The `analyze` command at `cli.py` line 879-882 correctly uses `"attractor"` but has no productive color-coding (only `verdict_style = "red" if metrics.verdict == "attractor" else "green"` which is different context).

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Metrics value extraction | Custom parser of metrics.json bytes | `json.loads()` + dict access on `per_metric_scores` key | Already done in existing code; just read the right key |
| Error propagation | Re-wrapping exceptions | Python's native `raise` (no transformation needed) | INT-V2-01 fix simply ensures NameError doesn't happen; the original exception re-raises unchanged |

**Key insight:** All three bugs are wiring errors, not logic errors. No algorithmic work needed. The correct logic already exists in adjacent code paths.

---

## Common Pitfalls

### Pitfall 1: Moving package_path Before try — Partial Duplication
**What goes wrong:** Moving `package_path = self.run_dir / "m_package.json"` before the try block while leaving a second assignment inside the try block (which was the original line 247).
**Why it happens:** Copy-paste caution — fear of removing existing code.
**How to avoid:** Remove the original line 247 assignment entirely. The pre-try assignment is the only initialization needed. The `write_text()` call on line 248 stays inside the try block — it should only execute after `_run_stage1()` succeeds.
**Warning signs:** Two assignments to `package_path` in the same method.

### Pitfall 2: INT-V2-02 Fix Uses Wrong Nesting Level
**What goes wrong:** Reading `metrics_data["steps"][0]["drift_score"]` instead of `metrics_data["per_metric_scores"]["drift"]`.
**Why it happens:** `StepMetrics` fields (`drift_score`, `stability_flag`, `novel_rate`) look similar to what the display wants, but they are per-step, not run-level aggregates.
**How to avoid:** Use `per_metric_scores` which is the run-level normalized float already computed by `attractor_classifier()`. Keys are `"drift"`, `"stability"`, `"novelty"` — map these to the display labels "Drift score", "Stability score", "Novelty rate".
**Warning signs:** Indexing into `steps` list in the summary function.

### Pitfall 3: Breaking the analyze Command's Color-Coding
**What goes wrong:** Inadvertently changing the `analyze` command's verdict styling (line 879) while fixing the `_print_v2_summary` color-coding (line 706).
**Why it happens:** Both locations handle verdict string comparison.
**How to avoid:** The `analyze` command already uses `"attractor"` correctly (only colors red; uses `else "green"` for non-attractor without checking the string). Only `_print_v2_summary` has the wrong `"no-attractor"` string on line 706.
**Warning signs:** Any edit to the `analyze` command function body.

### Pitfall 4: Fixing INT-V2-02 Breaks the Existing 4-Field Display
**What goes wrong:** Removing the entire `metric_fields` loop and replacing it with a different structure that accidentally drops `verdict`, `composite_score`, `framing_oscillation`, or `onset_step_index`.
**Why it happens:** Refactoring more than needed.
**How to avoid:** The fix only changes how `drift_score`, `stability_score`, `novelty_rate` are sourced. The other 4 fields (`verdict`, `composite_score`, `framing_oscillation`, `onset_step_index`) work correctly and should not be touched.

---

## Code Examples

Verified patterns from source inspection:

### Exact Location: INT-V2-01 (v2_orchestrator.py)

The try block starts at line 233. The problematic variable assignment is at line 247 (after `_run_stage1` call). The except handler that reads `package_path` is at line 283-300.

```python
# Source: src/attractor/runner/v2_orchestrator.py lines 233-300
# BEFORE (buggy):
try:
    package, stage1_eval_log = self._run_stage1(...)   # line 239
    package_path = self.run_dir / "m_package.json"     # line 247 — too late
    package_path.write_text(...)                        # line 248
    ...
except Exception as exc:
    ...
    if trajectory_path.exists() and package_path.exists():  # line 292 — NameError if Stage 1 fails
        ...

# AFTER (fixed):
package_path = self.run_dir / "m_package.json"         # BEFORE try
try:
    package, stage1_eval_log = self._run_stage1(...)
    package_path.write_text(...)                        # same write, now path pre-initialized
    ...
except Exception as exc:
    ...
    if trajectory_path.exists() and package_path.exists():  # now always defined
        ...
```

### Exact Location: INT-V2-02 (cli.py)

The metrics display loop is in `_print_v2_summary()` at lines 684-711.

```python
# Source: src/attractor/cli.py lines 684-711
# BEFORE (buggy) — 3 keys don't exist at metrics.json root:
metric_fields = [
    ("verdict", "Verdict"),
    ("composite_score", "Composite score"),
    ("drift_score", "Drift score"),          # BAD — no root key
    ("stability_score", "Stability score"),  # BAD — no root key
    ("novelty_rate", "Novelty rate"),         # BAD — no root key
    ("framing_oscillation", "Framing oscillation"),
    ("onset_step_index", "Onset step index"),
]

# AFTER (fixed) — read per_metric_scores for the 3 nested fields:
per_metric = metrics_data.get("per_metric_scores", {})

metric_fields = [
    ("verdict", "Verdict"),
    ("composite_score", "Composite score"),
    ("framing_oscillation", "Framing oscillation"),
    ("onset_step_index", "Onset step index"),
]
# ... loop for root fields ...

per_metric_fields = [
    ("drift", "Drift score"),
    ("stability", "Stability score"),
    ("novelty", "Novelty rate"),
]
# ... loop for per_metric fields ...
```

### Exact Location: INT-V2-03 (cli.py)

```python
# Source: src/attractor/cli.py line 706
# BEFORE (buggy):
elif value == "no-attractor":
    value_str = f"[bold green]{value_str}[/bold green]"

# AFTER (fixed):
elif value == "productive":
    value_str = f"[bold green]{value_str}[/bold green]"
```

### Verified: classifier.py verdict strings (source of truth)
```python
# Source: src/attractor/metrics/classifier.py line 109
verdict = "attractor" if composite_score >= composite_threshold else "productive"
# Only two possible values: "attractor" and "productive"
```

### Verified: per_metric_scores dict keys (source of truth)
```python
# Source: src/attractor/metrics/classifier.py lines 83-87
per_metric_scores: dict[str, float] = {
    "drift": drift_normalized,
    "stability": stability_normalized,
    "novelty": novelty_normalized,
}
# Keys: "drift", "stability", "novelty" (not "drift_score", etc.)
```

---

## State of the Art

| Old Approach | Current Approach | Notes |
|--------------|------------------|-------|
| N/A — all three bugs were introduced during Phase 6 development | Phase 7 patches them directly | No ecosystem/library changes involved |

**Bug provenance:**
- INT-V2-01: `package_path` was inside the try block because Stage 2 logic (which also uses `package_path`) was written later — the try/except boundary was not updated to match
- INT-V2-02: Display layer was written against an earlier schema draft where `drift_score` existed at root; schema was finalized with `per_metric_scores` nesting but CLI was not updated
- INT-V2-03: `"no-attractor"` was the original classifier verdict name; later renamed to `"productive"` in `classifier.py` but the CLI check was missed

---

## Open Questions

1. **Should the `metric_fields` loop be refactored into a single unified loop or kept as two separate loops?**
   - What we know: Both approaches produce the same display output
   - What's unclear: Project preference for code style (no CLAUDE.md found)
   - Recommendation: Keep two separate loops for clarity — root fields vs. per-metric fields have different dict access patterns. Avoids sentinel prefix hacks.

2. **Should INT-V2-02 display order match the current (buggy) order or reorder fields logically?**
   - What we know: Current order has drift/stability/novelty between composite_score and framing_oscillation
   - What's unclear: Whether researchers care about display order
   - Recommendation: Preserve approximate display order from current code (verdict, composite, drift, stability, novelty, oscillation, onset) — fewest visual surprises for researchers familiar with the existing output.

---

## Sources

### Primary (HIGH confidence)

- `src/attractor/runner/v2_orchestrator.py` — read entire file; confirmed bug location at lines 233-300 (`try` block structure, `package_path` assignment at line 247, except handler at line 292)
- `src/attractor/cli.py` — read entire file; confirmed buggy `metric_fields` list at lines 684-711, wrong string at line 706
- `src/attractor/metrics/classifier.py` — read entire file; confirmed `verdict = "productive"` at line 109, `per_metric_scores` keys at lines 83-87
- `src/attractor/metrics/schema.py` — read entire file; confirmed `RunMetrics` root fields vs. nested `per_metric_scores: dict[str, float]`
- `.planning/v2.0-MILESTONE-AUDIT.md` — read entire file; confirmed INT-V2-01/02/03 descriptions, severity, exact fix prescriptions
- `src/attractor/metrics/computer.py` — read entire file; confirmed `per_metric_scores` population path through `attractor_classifier()`

### Secondary (MEDIUM confidence)

- None needed — all bug locations and fixes are directly observable in source code.

### Tertiary (LOW confidence)

- None.

---

## Metadata

**Confidence breakdown:**
- Bug locations: HIGH — directly read from source files, cross-referenced with audit
- Fix approach: HIGH — audit specifies exact fixes; source confirms them; no ambiguity
- Impact on happy path: HIGH — all three fixes touch only error/display branches; happy path code is unchanged

**Research date:** 2026-03-13
**Valid until:** 2026-04-13 (stable codebase; only invalidated if schema or classifier changes)
