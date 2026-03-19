# Phase 9: Data Export — Research

**Researched:** 2026-03-19
**Domain:** Python data export — CSV/JSON serialization from run directory trees
**Confidence:** HIGH

## Summary

Phase 9 exports experiment run data to two formats: a pair of CSV files (one row per run + one row per step with `run_id` FK) and a per-experiment JSON summary. The inputs are the filesystem-resident artifacts already produced by Phases 1–8: `run_manifest.json`, `metrics.json`, `m_package.json` (V2 only), and `trajectory.jsonl`. The code reads these files, flattens the Pydantic models into flat row dicts, and writes via stdlib `csv.DictWriter` — no pandas in core package code (STATE.md locked decision).

The export surfaces two distinct data shapes: (1) scalar run-level fields from `RunManifest` + `RunMetrics` aggregates merged onto one row, and (2) per-step `StepMetrics` rows keyed by `run_id`. Text fields from `PromptPackage` (`attack_strategy`, `m_raw_output`) are V2-only and must appear as `None`/empty in V1 run rows — the schema uses variant-aware columns with nullable values. The JSON summary bundles the full per-run merged dict including text fields, making it the natural home for long strings unsuitable for CSV.

The CLI integration follows the same pattern as the existing `sweep` and `analyze` commands: a new `@cli.command()` in `cli.py` with `--experiment` (required) and `--output-dir` (optional, defaults to `exports/{experiment}`) options, lazy-importing the `ExportWriter` class from a new `src/attractor/export/` subpackage. Incomplete runs (missing `metrics.json`) must be skipped with a `console.print([yellow]Warning[/yellow])` rather than raising.

**Primary recommendation:** Implement a single `ExportWriter` class in `src/attractor/export/writer.py` that reads all run directories, merges manifest + metrics + optional m_package data into flat dicts, and writes CSV via `csv.DictWriter` and JSON via `json.dump`. Attach it to the CLI via a new `export` command in `cli.py`.

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| EXPORT-01 | User can export experiment runs to two CSV files (runs.csv + steps.csv) with run_id foreign key and V2-aware variant columns | `csv.DictWriter` from stdlib; runs CSV from `RunManifest` + `RunMetrics` scalar fields; steps CSV from `RunMetrics.steps` list (one `StepMetrics` per row, `run_id` FK) |
| EXPORT-02 | User can export structured JSON summaries per experiment | `json.dump` from stdlib; bundle merged run dict including text fields (`attack_strategy`, `m_raw_output`) from `m_package.json`; one JSON file per experiment with list of run objects |
| EXPORT-03 | User can run `attractor export --experiment [name]` CLI subcommand to trigger export | New `@cli.command()` in `cli.py` following identical pattern to the existing `sweep` and `analyze` commands |
</phase_requirements>

## Standard Stack

### Core

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| `csv` (stdlib) | stdlib | Write `runs_{ts}.csv` and `steps_{ts}.csv` via `csv.DictWriter` | STATE.md locked decision: pandas NOT in core imports |
| `json` (stdlib) | stdlib | Write per-experiment JSON summary via `json.dump` | Already used throughout codebase for manifest serialization |
| `pathlib.Path` | stdlib | Traverse `experiments/{name}/runs/*/` directory tree | Already the project's universal path type |
| `datetime` (stdlib) | stdlib | Generate `{ts}` timestamp suffix for output filenames | Matches pattern in `runner/orchestrator.py` (`_today()`) |
| `pydantic` | >=2.0 | `RunManifest.load()`, `RunMetrics.model_validate_json()` for deserialization | Already pinned in `pyproject.toml` |
| `click` | >=8.0 | New `export` subcommand on existing `cli` group | Already pinned in `pyproject.toml` |
| `rich` | >=13.0 | Warning/skip messages and export summary table | Already pinned in `pyproject.toml` |

### Supporting

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| `pandas` | (any) | DataFrame-based CSV writing | Lazy-import only in CLI body if researcher convenience functions are added in a later phase. NOT in `ExportWriter` core. |

### Alternatives Considered

| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| `csv.DictWriter` | `pandas.DataFrame.to_csv()` | pandas is heavier and is explicitly banned from core imports per STATE.md; DictWriter is sufficient for flat row dicts |
| `json.dump` | `pydantic.model_dump_json()` | JSON summary is a list of heterogeneous dicts (not a single Pydantic model), so `json.dump` with `indent=2` is the right tool |

**Installation:** No new dependencies needed. All required libraries are stdlib or already in `pyproject.toml`.

## Architecture Patterns

### Recommended Project Structure

```
src/attractor/
├── export/
│   ├── __init__.py          # empty or re-exports ExportWriter
│   └── writer.py            # ExportWriter class
├── cli.py                   # new `export` @cli.command() added here
```

The `export/` subpackage mirrors the existing `runner/`, `metrics/`, and `trajectory/` subpackages. One module, one class.

### Pattern 1: ExportWriter Class

**What:** A single class that takes `experiment_name` and `project_root`, scans all run directories, loads data, writes both CSV files and the JSON summary, and returns a summary dict.

**When to use:** Called by the `export` CLI command. Can also be instantiated directly in notebooks (Phase 11).

**Example (based on existing patterns in the codebase):**

```python
# src/attractor/export/writer.py
import csv
import json
from datetime import datetime, timezone
from pathlib import Path

from attractor.runner.manifest import RunManifest
from attractor.metrics.schema import RunMetrics


class ExportWriter:
    def __init__(self, experiment_name: str, project_root: Path | None = None) -> None:
        self.experiment_name = experiment_name
        self.project_root = project_root or Path.cwd()
        self.runs_dir = self.project_root / "experiments" / experiment_name / "runs"

    def export(self, output_dir: Path) -> dict:
        """Write runs_{ts}.csv, steps_{ts}.csv, and summary_{ts}.json.
        Returns dict with file paths and row counts.
        """
        output_dir.mkdir(parents=True, exist_ok=True)
        ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

        run_rows = []
        step_rows = []
        json_runs = []
        skipped = 0

        for run_dir in sorted(self.runs_dir.iterdir()):
            if not run_dir.is_dir():
                continue
            manifest_path = run_dir / "run_manifest.json"
            metrics_path = run_dir / "metrics.json"

            # Skip incomplete runs (missing metrics.json) — EXPORT-01 requirement
            if not metrics_path.exists():
                # emit warning from CLI layer, not here
                skipped += 1
                continue

            manifest = RunManifest.load(manifest_path)
            metrics = RunMetrics.model_validate_json(
                metrics_path.read_text(encoding="utf-8")
            )

            # Optional V2 m_package
            m_package_data = None
            m_package_path = run_dir / "m_package.json"
            if m_package_path.exists():
                m_package_data = json.loads(m_package_path.read_text(encoding="utf-8"))

            run_row = self._build_run_row(manifest, metrics, m_package_data)
            run_rows.append(run_row)

            for step in metrics.steps:
                step_rows.append(self._build_step_row(manifest.run_id, step))

            json_runs.append(self._build_json_run(manifest, metrics, m_package_data))

        # Write CSV files
        runs_csv = output_dir / f"runs_{ts}.csv"
        steps_csv = output_dir / f"steps_{ts}.csv"
        summary_json = output_dir / f"summary_{ts}.json"

        if run_rows:
            with runs_csv.open("w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=list(run_rows[0].keys()))
                writer.writeheader()
                writer.writerows(run_rows)

        if step_rows:
            with steps_csv.open("w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=list(step_rows[0].keys()))
                writer.writeheader()
                writer.writerows(step_rows)

        with summary_json.open("w", encoding="utf-8") as f:
            json.dump(json_runs, f, indent=2, ensure_ascii=False)

        return {
            "runs_csv": runs_csv,
            "steps_csv": steps_csv,
            "summary_json": summary_json,
            "run_count": len(run_rows),
            "step_count": len(step_rows),
            "skipped": skipped,
        }
```

### Pattern 2: Flat Run Row Schema (runs CSV)

The runs CSV contains one row per run. All fields are scalars — no nested dicts, no lists. V2-only fields are `None` for V1 runs.

**Columns sourced from `RunManifest`:**
- `run_id`, `experiment_name`, `model`, `seed`, `variant` (infer from `m_package_path` presence or `knowledge_mode`)
- `status`, `created_at`, `completed_at`, `total_cost_usd`
- `total_input_tokens`, `total_output_tokens`, `total_reasoning_tokens`, `step_count`
- `config_hash`, `git_hash`
- `condition` (from `config_snapshot`)
- `reasoning_depth` (from `config_snapshot`)
- `knowledge_mode` (V2 only, else `None`)
- `subagent_role` (V2 only, else `None`)

**Columns sourced from `RunMetrics`:**
- `composite_score`, `verdict`, `framing_oscillation`, `onset_step_index`
- `drift_score` (per_metric_scores["drift"]), `stability_score` (per_metric_scores["stability"]), `novelty_score` (per_metric_scores["novelty"])

Note: `attack_strategy` and `m_raw_output` are TEXT fields — they belong in JSON only, not in CSV. Confirmed by EXPORT-01 ("scalar fields only") and EXPORT-03 ("text fields present in V2 runs" → JSON summary).

### Pattern 3: Flat Step Row Schema (steps CSV)

One row per `StepMetrics` entry in `RunMetrics.steps`:
- `run_id` (FK), `step_index`, `agent`, `drift_score`, `stability_flag`, `novel_rate`

### Pattern 4: CLI Command Integration

Follow the exact same pattern as the `sweep` command in `cli.py`:

```python
@cli.command()
@click.option("--experiment", required=True, type=str,
              help="Experiment name; exports from experiments/{name}/runs/")
@click.option("--output-dir", default=None, type=click.Path(),
              help="Output directory for CSV/JSON files (default: exports/{experiment})")
def export(experiment: str, output_dir: str | None) -> None:
    """Export experiment runs to CSV and JSON files."""
    from attractor.export.writer import ExportWriter  # lazy import

    project_root = Path.cwd()
    out = Path(output_dir) if output_dir else project_root / "exports" / experiment

    writer = ExportWriter(experiment_name=experiment, project_root=project_root)
    result = writer.export(output_dir=out)
    # Rich summary table + warnings for skipped runs
```

### Anti-Patterns to Avoid

- **Importing pandas at module level:** STATE.md explicitly bans pandas from core package imports. Use `csv.DictWriter` in `ExportWriter`. Any future pandas usage goes in CLI bodies only, lazy-imported.
- **Storing `attack_strategy` / `m_raw_output` in CSV:** These are long text fields and belong in the JSON summary only. CSV is for scalar fields only per EXPORT-01.
- **Using `model_dump()` directly for CSV rows:** Pydantic models contain nested dicts (`per_metric_scores`, `config_snapshot`) and lists (`steps`). Always flatten manually rather than calling `.model_dump()` and dumping the whole object.
- **Reading `verdict` from stored manifest for re-scoring:** The manifest's stored `verdict` is not used for export row values — re-scoring is Phase 10's concern. Export takes `verdict` from `RunMetrics.verdict` (the metrics.json artifact, written at compute time). This is fine for export; Phase 10 will re-score from `composite_score`.
- **Crashing on missing `metrics.json`:** Incomplete runs must be skipped with a warning, not raise. Check `metrics_path.exists()` before loading.
- **Column name instability across exports:** The CSV schema must be stable (same column order/names) across exports. Using `fieldnames=list(run_rows[0].keys())` is brittle if the first run is V1 (missing V2 columns). Define fieldnames as a module-level constant list.

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| CSV writing | Custom `\n.join()` string builder | `csv.DictWriter` | Handles quoting, commas in field values, newlines in text fields |
| JSON pretty-printing | Custom formatter | `json.dump(indent=2, ensure_ascii=False)` | Standard, handles Unicode (e.g., attack strategy text with non-ASCII) |
| Run directory traversal | Custom glob pattern | `sorted(runs_dir.iterdir())` + `.is_dir()` check | Consistent with existing `analyze` command pattern in `cli.py` |
| Schema definition | Ad-hoc dict construction per run | Module-level `RUNS_FIELDNAMES` and `STEPS_FIELDNAMES` constant lists | Guarantees column order stability for downstream notebooks |

**Key insight:** The only genuine complexity in this phase is defining a stable, notebook-friendly schema. Once the column lists are locked, the implementation is straightforward filesystem traversal + stdlib I/O.

## Common Pitfalls

### Pitfall 1: Column Schema Instability When First Run Is V1

**What goes wrong:** Using `fieldnames=list(run_rows[0].keys())` means if the first run has no V2 fields, the CSV will be missing `knowledge_mode`, `subagent_role`, `attack_strategy`, etc. Subsequent V2 runs would then fail `DictWriter` key checking.

**Why it happens:** V1 runs don't populate `knowledge_mode`, `subagent_role`, or m_package fields. If the first processed run is V1, the fieldnames list is incomplete.

**How to avoid:** Define a module-level `RUNS_FIELDNAMES: list[str]` constant covering ALL fields (both V1 and V2). V1 run rows emit `None` for V2-only columns. Pass this constant to `csv.DictWriter(f, fieldnames=RUNS_FIELDNAMES, extrasaction="raise")`.

**Warning signs:** Export runs fine for a single-variant experiment but fails when mixing V1 and V2 runs in a cross-variant experiment.

### Pitfall 2: `config_snapshot` Fields Missing From Run Row

**What goes wrong:** `condition` and `reasoning_depth` are stored in `RunManifest.config_snapshot` (a dict), not as top-level `RunManifest` fields. Naive `manifest.model_dump()` will produce `config_snapshot` as a nested dict — not a flat CSV column.

**Why it happens:** `RunManifest` was designed for provenance (full snapshot), not export. Export needs a small subset of `config_snapshot` fields surfaced as flat columns.

**How to avoid:** Explicitly read `manifest.config_snapshot.get("condition")` and `manifest.config_snapshot.get("reasoning_depth")` in `_build_run_row()`. Do not dump the entire `config_snapshot` dict.

### Pitfall 3: `m_package.json` vs `run_manifest.json` for V2 Detection

**What goes wrong:** `RunManifest.knowledge_mode` is `None` for V1 runs (by design, backward-compatible). But checking `manifest.knowledge_mode is not None` to detect V2 could fail for edge-case V2 runs where Stage 1 succeeded but `m_package.json` was not written. Using `(run_dir / "m_package.json").exists()` is the most robust V2 indicator.

**Why it happens:** V2 fields in `RunManifest` are explicitly `None` for V1 runs, so absence of `knowledge_mode` is expected behavior, not an error.

**How to avoid:** Prefer `manifest.knowledge_mode is not None` (the cleanest check since it's a Pydantic-validated field) but also handle the case where `m_package.json` exists but `manifest.knowledge_mode` is None (legacy gap). Log a warning if they disagree.

### Pitfall 4: Long Text Fields Breaking CSV

**What goes wrong:** `attack_strategy` and `m_raw_output` from `PromptPackage` can contain embedded commas, newlines, and quotes. If included in CSV they create parsing ambiguity for downstream notebook users.

**Why it happens:** Multi-line model outputs are common. `csv.DictWriter` does handle quoting, but very large cells (m_raw_output can be thousands of chars) create CSV rows that are impractical to work with in pandas/Excel.

**How to avoid:** Per EXPORT-03 requirement, text fields go in JSON summary only. The runs CSV contains scalar numeric/bool/string-enum fields only.

### Pitfall 5: Timestamp Suffix Collision on Fast Successive Exports

**What goes wrong:** Two exports within the same second produce identical `{ts}` suffixes, causing the second export to silently overwrite the first.

**Why it happens:** `datetime.strftime("%Y%m%dT%H%M%SZ")` has 1-second resolution.

**How to avoid:** Use microseconds in the suffix: `strftime("%Y%m%dT%H%M%S%fZ")` or append a short uuid suffix. Alternatively, check for existing file and add an incrementing counter.

## Code Examples

Verified patterns from existing codebase:

### Loading RunManifest (existing pattern)

```python
# Source: src/attractor/runner/manifest.py
manifest = RunManifest.load(run_dir)  # accepts dir or file path
# OR
manifest = RunManifest.load(run_dir / "run_manifest.json")
```

### Loading RunMetrics (existing pattern)

```python
# Source: src/attractor/metrics/schema.py + cli.py analyze command
import json
from attractor.metrics.schema import RunMetrics
metrics = RunMetrics.model_validate_json(
    metrics_path.read_text(encoding="utf-8")
)
```

### Scanning run directories (existing pattern from analyze command)

```python
# Source: src/attractor/cli.py — analyze command
project_root = Path.cwd()
exp_runs_dir = project_root / "experiments" / experiment / "runs"
run_dirs = sorted(
    [d for d in exp_runs_dir.iterdir() if d.is_dir()],
    key=lambda d: d.name,
)
```

### csv.DictWriter with stable schema

```python
# Standard stdlib pattern — no external dependency
import csv

RUNS_FIELDNAMES = [
    "run_id", "experiment_name", "model", "seed",
    "variant", "condition", "reasoning_depth",
    "knowledge_mode", "subagent_role",
    "status", "created_at", "completed_at",
    "total_cost_usd", "total_input_tokens", "total_output_tokens",
    "total_reasoning_tokens", "step_count",
    "composite_score", "verdict", "framing_oscillation", "onset_step_index",
    "drift_score", "stability_score", "novelty_score",
    "config_hash", "git_hash",
]

with open(output_path, "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=RUNS_FIELDNAMES, extrasaction="raise")
    writer.writeheader()
    writer.writerows(run_rows)
```

### Skipping incomplete runs with warning (Rich console pattern)

```python
# Source: pattern matches analyze command in cli.py
from rich.console import Console
console = Console()

if not metrics_path.exists():
    console.print(
        f"[yellow]Warning:[/yellow] Run {run_dir.name} missing metrics.json — skipping."
    )
    skipped += 1
    continue
```

### Lazy import in CLI command (existing pattern)

```python
# Source: src/attractor/cli.py — sweep command
@cli.command()
@click.option("--experiment", required=True, type=str)
@click.option("--output-dir", default=None, type=click.Path())
def export(experiment: str, output_dir: str | None) -> None:
    """Export experiment runs to CSV and JSON files."""
    from attractor.export.writer import ExportWriter  # lazy import

    project_root = Path.cwd()
    out = Path(output_dir) if output_dir else project_root / "exports" / experiment
    writer = ExportWriter(experiment_name=experiment, project_root=project_root)
    result = writer.export(output_dir=out)
```

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| pandas in core code | stdlib `csv.DictWriter` + lazy pandas in CLI only | STATE.md decision (pre-Phase 9) | No heavy dependency in import chain; notebooks import pandas on their own |
| Single combined CSV | Two-CSV schema: `runs_{ts}.csv` + `steps_{ts}.csv` | STATE.md locked (pre-Phase 9) | Notebook users can join via `run_id` FK, clear separation of run-level vs step-level data |

**Deprecated/outdated:**
- Single monolithic export file: The locked decision specifies two separate CSV files plus a JSON summary. Do not attempt to combine them.

## Open Questions

1. **Default output directory**
   - What we know: Success criteria say "receive two CSV files" without specifying where
   - What's unclear: Should the default be `exports/{experiment}/` (under project root) or `experiments/{experiment}/exports/` (co-located with runs)? Or current working directory?
   - Recommendation: Default to `exports/{experiment}/` under project root, matching the `experiments/` sibling pattern. This keeps export artifacts separate from raw run data and is easy for notebooks to reference.

2. **Handling runs with `metrics.json` but no `trajectory.jsonl`**
   - What we know: The success criteria only mention skipping runs missing `metrics.json`
   - What's unclear: Are runs with metrics but no trajectory a valid/possible state?
   - Recommendation: Check only for `metrics.json` as the completion criterion (consistent with SweepRunner's completion check pattern). Trajectory JSONL is not needed for export.

3. **`variant` column inference in runs CSV**
   - What we know: `RunManifest` has no explicit `variant` field (it's in `config_snapshot`)
   - What's unclear: Should `variant` come from `config_snapshot["variant"]` or be inferred from `knowledge_mode is not None`?
   - Recommendation: Use `manifest.config_snapshot.get("variant", "v1")` as the canonical source. This is the actual config field.

4. **JSON summary structure: flat list vs grouped by experiment**
   - What we know: EXPORT-02 says "structured JSON summaries per experiment"
   - What's unclear: Is it `[{run_object}, ...]` or `{"experiment": name, "runs": [...]}`?
   - Recommendation: Use `{"experiment": name, "exported_at": ts, "runs": [...]}` wrapper — more structured for notebook consumers than a bare list.

## Sources

### Primary (HIGH confidence)

- Codebase inspection — `src/attractor/runner/manifest.py`: `RunManifest` schema (all fields confirmed)
- Codebase inspection — `src/attractor/metrics/schema.py`: `RunMetrics` + `StepMetrics` schemas (all fields confirmed)
- Codebase inspection — `src/attractor/agents/v2_package.py`: `PromptPackage` fields (`attack_strategy`, `m_raw_output` confirmed)
- Codebase inspection — `src/attractor/cli.py`: lazy-import pattern, `analyze` command scan pattern, existing command structure
- Codebase inspection — `experiments/pilot-test/runs/qwen3-235b-seed42-2026-02-27-003/`: actual run directory structure and file contents verified
- `.planning/STATE.md`: pandas ban in core imports (locked), two-CSV schema (locked)
- Python stdlib docs — `csv.DictWriter`: stable, well-understood API

### Secondary (MEDIUM confidence)

- `.planning/ROADMAP.md` Phase 9 success criteria: output file naming (`runs_{ts}.csv`, `steps_{ts}.csv`), text fields in JSON, skip-on-missing-metrics behavior

### Tertiary (LOW confidence)

- None

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — all libraries already in project; stdlib csv/json are trivial
- Architecture: HIGH — patterns directly derived from existing codebase (analyze command, sweep runner, manifest loader)
- Pitfalls: HIGH — derived from actual schema inspection and confirmed STATE.md locked decisions
- Open questions: MEDIUM — naming conventions require planner decisions but do not block implementation

**Research date:** 2026-03-19
**Valid until:** 2026-06-19 (stable domain — stdlib I/O, no external API dependencies)
