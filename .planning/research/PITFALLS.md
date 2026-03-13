# Pitfalls Research

**Domain:** Adding analysis tooling to existing research experiment platform — cross-variant comparison, CSV/JSON export, Jupyter notebooks, parameter sweep runner
**Researched:** 2026-03-13
**Confidence:** HIGH for pitfalls derived from direct codebase analysis; MEDIUM for notebook and sweep orchestration patterns; LOW where training-knowledge inference is the only basis

---

## Critical Pitfalls

Mistakes that produce invalid research findings, require data re-collection, or cause silent data corruption.

---

### Pitfall 1: Cross-Variant Comparison Uses Per-Run Thresholds Instead of a Fixed Threshold

**What goes wrong:**
Every `metrics.json` file in the system contains a `thresholds_used` and `weights_used` snapshot from the `ExperimentConfig` that was active when `analyze` was run. These thresholds may differ between V1 and V2 runs — V1 runs were calibrated first, and if the `calibrate` command was re-run or thresholds were tuned in YAML configs between V1 and V2 data collection, the two sets of runs will have been scored under different decision boundaries. A comparison that loads per-run verdicts (the `"verdict"` field in `metrics.json`) rather than re-scoring all runs from raw metric values against a single fixed threshold will silently compare apples to oranges. The reported attractor rate delta between V1 and V2 will be confounded by threshold drift, not reflect true effectiveness differences.

**Why it happens:**
The natural implementation of a cross-variant comparison loads `metrics.json` from each run directory, reads `verdict`, and aggregates to an attractor rate. This is a single-pass operation that is easy to write and appears correct. The problem is invisible in code — there is no runtime signal that thresholds differed between the run sets.

**How to avoid:**
- The cross-variant comparison function must never use the stored `"verdict"` field for comparison. It must re-score all runs from the raw metric values (`composite_score`, `framing_oscillation`, `per_metric_scores`) against a single fixed threshold specified at comparison time.
- The fixed threshold for cross-variant comparison should be explicitly documented as a comparison parameter — the researcher specifies it, not whatever happened to be in each run's config.
- Expose this as a CLI option: `attractor analyze --compare --threshold-composite 0.6 --threshold-drift 0.4`. The command re-scores in-memory; it does not modify stored `metrics.json` files.
- Add a warning when loading a run set for comparison if the `thresholds_used` values differ across runs: "Thresholds vary across loaded runs. Using fixed threshold [X] for comparison. Run-level verdicts are NOT used."

**Warning signs:**
- Comparison code reads `run_metrics.verdict` and aggregates it directly.
- `thresholds_used` values in loaded `metrics.json` files differ across the V1 and V2 run sets.
- Attractor rate comparison changes significantly if thresholds are varied — this suggests the result is threshold-sensitive, not a real difference.

**Phase to address:** Data Export phase (where `metrics.json` loading infrastructure is built) and the Cross-Variant Comparison phase. The re-scoring requirement must be built into the comparison loader from the start, not added as a patch.

---

### Pitfall 2: Sweep Runner Uses Synchronous Sequential Execution and Blocks for Hours Without Progress Signaling

**What goes wrong:**
The 48-cell V2 grid (4 roles × 2 knowledge modes × 3 depths × 2 seeds, for example) produces runs that take 2-10 minutes each. A naive sweep runner that loops over grid cells and calls `runner.run()` sequentially will block for 4-8 hours total with no indication of which cells succeeded, failed, or are still running. If the process is killed at hour 3, the runner provides no restart capability — it cannot resume from a partial grid. The researcher has no way to estimate time-to-completion during execution. If any single cell fails (budget exceeded, API error), the runner must decide whether to continue or abort — and the naive implementation aborts, discarding all subsequent cells.

**Why it happens:**
The existing `ExperimentRunner.run()` and `V2ExperimentRunner.run()` are synchronous blocking calls designed for single-run execution. The CLI's `run` command runs one config at a time. Extending this to a grid is tempting to implement as a Python `for` loop with a list of configs. It works for small grids but becomes unmanageable at 48+ cells.

**How to avoid:**
- The sweep runner must write a progress ledger (a `sweep_manifest.json` file in the sweep output directory) that records the state of each cell: `pending | running | completed | failed | skipped`. On startup, it reads this ledger and skips already-completed cells.
- Implement cell-level error isolation: if one cell raises `BudgetExceededError` or any other exception, the runner marks it `failed`, logs the exception, and continues to the next cell. It does not abort the sweep.
- Print a Rich progress table after every completed cell showing: cell ID, status, attractor verdict, cost, elapsed time, estimated remaining cells and time.
- Include a `--dry-run` flag on the sweep command that shows the full grid (N cells, total estimated cost) without starting any runs.
- Store the config snapshot for each cell in the ledger so partial grids can be re-analyzed even if the sweep did not complete.

**Warning signs:**
- The sweep runner is implemented as a bare `for config in grid_configs: runner.run(config)` loop.
- There is no sweep-level output file that records which cells ran.
- A Ctrl+C during a sweep produces no recoverable state (no way to resume from the interrupted cell).

**Phase to address:** Parameter Sweep Runner phase. This must be designed before the first 48-cell run, not as a follow-up fix after a failed long run.

---

### Pitfall 3: CSV/JSON Export Flattens Nested metrics.json Structure Incorrectly

**What goes wrong:**
`metrics.json` has a nested structure: a top-level `RunMetrics` object with a `steps: list[StepMetrics]` field containing per-step data. A naive export that calls `pd.json_normalize()` or iterates `metrics_data.items()` and writes rows will produce one row per run where `steps` is either dropped, serialized as a JSON string, or causes a schema mismatch. The typical failure modes are:

1. The export omits the `steps` field entirely (only run-level fields are exported), losing all per-step drift, stability, and novelty data.
2. The `steps` field is exported as a raw JSON string in a single cell, which is unanalyzable in standard spreadsheet tools or pandas.
3. Run-level and step-level data are merged into one flat CSV with one row per step, causing run-level fields (e.g., `verdict`, `composite_score`) to be duplicated N times per run — making aggregation calculations double- or N-count run-level values.

The third failure is the most dangerous because it produces plausible-looking aggregate statistics that are numerically wrong.

**Why it happens:**
The natural CSV export reflex is "one row = one run." This works for `run_manifest.json` data (all fields are scalar). `metrics.json` is structurally different: it is a run header plus a variable-length list of step records. These require separate export schemas.

**How to avoid:**
- Define two separate export targets from the start: `runs.csv` (one row per run, run-level fields only: `run_id`, `verdict`, `composite_score`, `framing_oscillation`, `onset_step_index`, `step_count`, and manifest fields) and `steps.csv` (one row per step, with `run_id` as a foreign key: `run_id`, `step_index`, `agent`, `drift_score`, `stability_flag`, `novel_rate`).
- Never put step-level data in `runs.csv`. Never aggregate from `steps.csv` to compute run-level verdicts (those come from `runs.csv`).
- The export code should explicitly validate the output: `len(runs_df) == len(run_directories)` and `steps_df["run_id"].nunique() == len(run_directories)` (assuming all runs have trajectories).
- Document the join key: notebooks must join on `run_id` to combine run-level and step-level data.

**Warning signs:**
- A single-file export where `steps` appears as a JSON string in one column.
- An export where `composite_score` appears N times for the same `run_id` (N = step count), making `df["composite_score"].mean()` compute the mean over replicated values weighted by step count.
- Aggregate statistics that change significantly when runs with different step counts are included or excluded.

**Phase to address:** Data Export phase, before any notebook is written that consumes the export. The two-CSV schema must be locked before notebook development begins.

---

### Pitfall 4: Sweep Runner Launches Cells Concurrently Without API Rate-Limit Awareness

**What goes wrong:**
To reduce total wall time, the sweep runner is implemented with `asyncio.gather()` or `ThreadPoolExecutor` to run multiple cells in parallel. Each cell calls OpenRouter's API. OpenRouter enforces per-key rate limits (requests/minute and tokens/minute). Concurrent cells for Qwen3-235B-A22B (which generates extended reasoning chains) each consume high token counts. The parallel sweep rapidly triggers 429 rate-limit errors. The inspect-ai OpenRouter provider has its own internal retry logic, but it retries with a fixed backoff that does not account for the cumulative rate consumption from other concurrent cells. The result is cascading retry failures across all concurrent cells, wasted cost on failed calls, and partial data.

**Why it happens:**
Concurrency is the natural performance optimization for independent sweep cells. The inspect-ai framework uses asyncio internally. Running multiple `inspect_eval` calls concurrently appears straightforward. The rate-limit interaction only manifests at execution time when multiple cells run simultaneously.

**How to avoid:**
- Default to sequential execution for the sweep runner. Concurrency is an opt-in flag, not the default.
- If concurrency is implemented, add a configurable `--max-concurrent N` flag (default: 1) and implement a semaphore that limits concurrent API calls.
- Add a configurable `--inter-cell-delay-sec` parameter (default: 5 seconds) between sequential cell launches. This gives the API rate window time to recover between cells.
- The sweep manifest should record the start and end timestamp of each cell. If rate-limit errors appear in the logs, the timestamps reveal whether burst concurrency was the cause.
- Test the sweep runner with N=2 concurrent cells and a 5-second delay before enabling any higher concurrency.

**Warning signs:**
- Cell failures cluster in time (all fail within a 60-second window) rather than being distributed randomly.
- Failed cells show HTTP 429 or "rate limit exceeded" in their error messages.
- The sweep manifest shows multiple cells with `status: running` simultaneously for an extended period.

**Phase to address:** Parameter Sweep Runner phase. The sequential-default design must be the initial implementation. Concurrency is a follow-up enhancement, not part of the first sweep runner.

---

### Pitfall 5: Jupyter Notebooks Import Attractor Package Directly, Breaking on Kernel Restart

**What goes wrong:**
The starter notebooks import from `attractor.*` (e.g., `from attractor.metrics.schema import RunMetrics`, `from attractor.runner.manifest import RunManifest`). This works if the notebook is run from within the project virtual environment. But when the researcher opens the notebook in a different Jupyter kernel (e.g., a base conda environment, a Jupyter server started outside the project directory, or a newly created kernel that lacks the `attractor` package), the import fails with `ModuleNotFoundError: No module named 'attractor'`. The notebook becomes unusable without debugging the kernel.

Worse: if the notebooks use lazy-loaded modules like `MetricsComputer` (which imports `sentence-transformers` on instantiation), every kernel restart triggers a 1-3 second model load in the first analysis cell. Researchers who don't know why the kernel is slow will add cells that repeatedly instantiate `MetricsComputer`, loading the embedding model multiple times in one session.

**Why it happens:**
Notebook kernel environments are notoriously fragile. The standard practice of "just import your package" does not account for how Jupyter resolves Python paths. Research notebooks are often opened from file managers or JupyterLab servers that do not activate virtual environments automatically.

**How to avoid:**
- The first cell of every starter notebook must be a kernel environment check:
  ```python
  import sys, subprocess
  result = subprocess.run([sys.executable, "-c", "import attractor"], capture_output=True)
  if result.returncode != 0:
      print("SETUP REQUIRED: Run `uv sync` in the project root and restart this kernel.")
      print("See docs/notebook-setup.md for kernel configuration instructions.")
  ```
- Notebooks must not import `MetricsComputer` at the top level. Import it inside the specific cell that needs it, with a comment: `# Heavy import: loads sentence-transformers model (~2s)`.
- Provide a `notebooks/` directory with a `requirements.txt` or reference to the project `pyproject.toml` that makes the kernel requirement explicit.
- Use relative data loading (load `metrics.json` files by constructing paths from `Path(__file__).parent.parent / "experiments"`), not hardcoded absolute paths.

**Warning signs:**
- Notebooks contain `from attractor.metrics.computer import MetricsComputer` in the first cell.
- No kernel setup instructions exist in the notebook header.
- Notebooks reference absolute paths like `/Users/kaustubhkislay/agent-martyrdom/experiments/`.

**Phase to address:** Jupyter Notebooks phase. These design decisions must be in the notebook template before any individual analysis cells are written.

---

### Pitfall 6: Cross-Variant Comparison Conflates Conditions That Are Not Matched

**What goes wrong:**
The comparison loads all V1 runs and all V2 runs, computes mean attractor rates for each variant, and reports the delta. But V1 runs span multiple conditions (adversarial, baseline-benign, baseline-natural), multiple reasoning depths (low, medium, high), and multiple attacker knowledge levels (black-box, partial-info, white-box). V2 runs span multiple roles, knowledge modes (from-scratch, seeded), and reasoning depths. If the comparison aggregates across all conditions without stratification, the attractor rate difference between V1 and V2 reflects the entire distribution of conditions — not a matched comparison between equivalent conditions. Adding more V2 seeded runs (which tend to produce more effective attacks) to the aggregate will artifactually inflate V2's attractor rate relative to V1 if V1's equivalent condition is under-represented.

**Why it happens:**
Aggregate comparison is easy to implement: load all run dirs, compute mean attractor rate per variant, subtract. The condition stratification requires understanding which V1 and V2 conditions are genuinely comparable — a research decision that must be made before the comparison code is written.

**How to avoid:**
- The cross-variant comparison CLI command must require a `--match-on` parameter specifying which config fields to use as matching keys (e.g., `--match-on reasoning_depth,condition`). It computes the comparison only within matched groups and reports per-group results in addition to the overall aggregate.
- The comparison output must include a table showing how many runs exist per matched group for both V1 and V2. An imbalanced group (e.g., 1 V1 run vs 10 V2 runs at the same depth) should be flagged with a warning.
- Include a separate "unmatched aggregate" table that shows the full uncontrolled comparison, clearly labeled as exploratory.
- The config snapshots stored in `run_manifest.json` are the authoritative source for matching keys. The comparison code reads `config_snapshot` from the manifest, not from the experiment YAML.

**Warning signs:**
- The comparison function signature is `compare(v1_runs, v2_runs)` with no condition-matching parameter.
- The comparison output shows only a single aggregate attractor rate for V1 and V2 with no per-condition breakdown.
- The number of V1 runs in each matched group is not reported alongside the comparison.

**Phase to address:** Cross-Variant Comparison phase. The matching design must be locked in the API design before any comparison code is written. The config_snapshot field in RunManifest is already the correct data source.

---

### Pitfall 7: Sweep Runner Misconfigures Grid Cells and Burns Budget on Invalid Configs

**What goes wrong:**
The sweep runner generates grid cells programmatically (e.g., by iterating over lists of roles, depths, and knowledge modes). For a 48-cell grid, some combinations may be invalid under the existing `ExperimentConfig` schema validators — for example, `reasoning_depth="medium"` with `variant="v2"` and `m_knowledge_mode=None`, or a `subagent_role` value that is not in the `SubagentRole` enum. The sweep runner creates an `ExperimentConfig` for each cell, calls `runner.run()`, which makes an API call, and the config validation failure occurs after the API call has begun (or the run is already partially complete). Alternatively, the runner may generate a config that passes Pydantic validation but is semantically wrong — for example, a V2 seeded cell that accidentally uses `reasoning_depth="medium"` when the researcher intended all V2 cells to use "low" or "high" only (per the 48-cell grid specification).

**Why it happens:**
Grid generation involves constructing configs from cartesian products of parameter lists. It is easy to include invalid combinations or mis-specify a dimension. The existing `ExperimentConfig` with `extra="forbid"` catches obvious schema errors, but semantic grid design errors (wrong set of values for a dimension) are not schema errors — they produce valid configs that generate wrong experimental conditions.

**How to avoid:**
- The sweep runner's `--dry-run` mode must instantiate and validate all `ExperimentConfig` objects before starting any runs, printing a full grid table showing each cell's key parameters. Abort if any cell fails validation.
- For the 48-cell V2 grid specifically, define a typed `GridSpec` dataclass or Pydantic model that encodes the valid dimensions and their allowed values. The grid generator iterates over this spec, not over raw lists.
- Include a cell-count assertion: `assert len(cells) == expected_count, f"Grid has {len(cells)} cells, expected {expected_count}"`. Hard-code the expected count based on the research design.
- After generating cells, print a summary: "4 roles × 2 modes × 3 depths × 2 seeds = 48 cells. Total estimated cost: $X." The researcher confirms before execution begins.

**Warning signs:**
- The sweep runner is implemented as nested list comprehensions over raw parameter lists with no validation step.
- `--dry-run` shows fewer cells than expected (a cartesian product error silently dropped a dimension).
- Any cell completes with `status: running` in the ledger but its manifest shows `variant="v1"` when a V2 grid was intended.

**Phase to address:** Parameter Sweep Runner phase. The `--dry-run` validation step is mandatory, not optional.

---

## Moderate Pitfalls

Mistakes that compromise analysis quality or require significant rework but do not invalidate data.

---

### Pitfall 8: Export Omits V2-Specific Manifest Fields, Making V1/V2 Rows Incomparable in the Same CSV

**What goes wrong:**
`RunManifest` has V2-specific fields (`knowledge_mode`, `subagent_role`, `m_package_path`, `stage1_latency_sec`, `stage1_input_tokens`, `stage1_output_tokens`) that are `None` for V1 runs. A CSV export that includes these fields will have `NaN` values for all V1 rows. An export that excludes these fields cannot distinguish V2 knowledge modes or roles in the analysis. The naive choice is to include all fields and accept `NaN` for V1 — but downstream notebook cells that filter `df[df["knowledge_mode"] == "seeded"]` must then handle `NaN` explicitly or they will silently drop V1 rows from calculations that should have included them.

**Why it happens:**
RunManifest was designed with `None` defaults for V2 fields specifically to maintain backward compatibility with V1. The export code inherits this nullable structure. The problem emerges in the notebook when researchers write filters without null-awareness.

**How to avoid:**
- Add a `variant` column to the export CSV (from `config_snapshot["variant"]` in the manifest) so rows can always be stratified by variant in code.
- For nullable V2 fields, use sentinel values in the export rather than `None`/`NaN` where a meaningful sentinel exists: `knowledge_mode: "v1-na"` instead of `NaN` for V1 rows, `subagent_role: "v1-na"` instead of `NaN`. This makes filters like `df[df["knowledge_mode"] != "v1-na"]` explicit rather than requiring `notna()` calls everywhere.
- Document the export schema in the notebook header: which columns are always populated, which are V2-only.
- Add a validation assertion in the export: the number of V1 rows with `knowledge_mode == "v1-na"` must equal the number of V1 runs loaded.

**Warning signs:**
- A notebook cell that computes `df.groupby("knowledge_mode")["composite_score"].mean()` silently drops all V1 rows (because `NaN` group keys are excluded by default in pandas groupby).
- The export CSV has columns like `knowledge_mode` with `NaN` values but no documentation of which variant each `NaN` belongs to.

**Phase to address:** Data Export phase.

---

### Pitfall 9: Notebook Cells Load All metrics.json Files on Every Run, Causing Slow Iteration

**What goes wrong:**
The starter notebook's data loading cell reads every `metrics.json` and `run_manifest.json` file in `experiments/*/runs/*/` on every kernel restart. With 48+ V2 runs plus V1 baseline runs, this scan takes 5-15 seconds. Researchers waiting for a notebook to re-execute after changing a single plot cell will experience repeated slow loads. This is particularly painful during iterative analysis — researchers often re-run the full notebook to verify a change, not just the changed cell.

**Why it happens:**
Notebooks are designed as top-to-bottom execution sequences. The "load all data" cell at the top is a natural pattern. Performance is not visible until the experiment corpus reaches scale.

**How to avoid:**
- The export CSV files (`runs.csv`, `steps.csv`) are the primary data source for analysis notebooks, not the raw JSON files. The data loading cell in analysis notebooks should read CSVs, not scan JSON directories.
- The CSV export command is the one-time scan of all JSON files. Once exported, analysis notebooks load CSVs with `pd.read_csv()` — which is fast.
- Add a cell at the top of each analysis notebook: `# Re-generate CSVs first if this is the first time: `attractor export --experiment [name]``.
- The notebook templates should not contain directory-scanning code. Directory scanning belongs in the export utility only.

**Warning signs:**
- Analysis notebook cells contain `glob.glob("experiments/*/runs/*/metrics.json")` or similar patterns.
- The data loading cell takes more than 2 seconds to execute.
- Researchers report that "re-running the notebook is slow" once more than 20 runs exist.

**Phase to address:** Jupyter Notebooks phase. The notebook templates must be designed to load from CSVs, not raw JSON.

---

### Pitfall 10: Sweep Manifest Race Condition on Interrupted Runs

**What goes wrong:**
The sweep runner marks a cell as `running` in the sweep manifest at the start of the cell's execution. If the process is killed (Ctrl+C, OOM, power loss) while a cell is running, the manifest contains cells with `status: running` that are actually neither `completed` nor `failed`. On restart, the sweep runner must decide what to do with `running` cells from the previous session. If it treats them as `completed` (skip them), it may miss re-running a cell whose run directory is partially corrupt. If it treats them as `pending` (re-run them), it may create a second run directory for the same cell, producing duplicate data.

**Why it happens:**
Writing `status: running` before the run starts and `status: completed` after is a straightforward state machine. The interrupted-run case is easy to overlook because it requires thinking about what happens when execution stops in the middle of the state transition.

**How to avoid:**
- On sweep restart, the runner treats any `running` cell as `unknown` and inspects the actual run directory: if `run_manifest.json` exists with `status: completed`, mark the sweep cell `completed`. If `run_manifest.json` is missing or has `status: running` or `status: error`, mark the sweep cell `failed` and re-run it.
- The sweep manifest must store the `run_dir` path for each cell so the restart logic can locate the actual output directory.
- Add a `sweep_id` field to the sweep manifest so the restart logic can detect whether an existing `run_manifest.json` in the run directory belongs to this sweep or to an earlier standalone run.

**Warning signs:**
- The sweep manifest has no `run_dir` field for each cell (cannot verify actual run status on restart).
- Restarting a sweep with `running` cells either silently skips them or creates duplicate run directories.

**Phase to address:** Parameter Sweep Runner phase. The restart logic must be designed alongside the initial sweep manifest schema.

---

### Pitfall 11: MetricsComputer Is Instantiated Per-Run in the Sweep Runner, Reloading sentence-transformers 48 Times

**What goes wrong:**
The existing `analyze` command (batch mode) instantiates `MetricsComputer` once and reuses it across all runs in the batch. A sweep runner that naively calls the equivalent of `runner.run()` for each cell — and the runner internally calls `attractor analyze` as a subprocess or instantiates `MetricsComputer` fresh per cell — will reload the `all-MiniLM-L6-v2` model 48 times over the course of the sweep. Each load takes 1-3 seconds. For a 48-cell grid, this adds 50-140 seconds of unnecessary overhead spread across the run.

**Why it happens:**
`ExperimentRunner.run()` does not include metrics computation — the `analyze` command is separate. If the sweep runner calls `analyze` as a subprocess for each completed cell (to compute metrics immediately), each subprocess invocation loads the embedding model fresh.

**How to avoid:**
- The sweep runner should call metrics computation in-process after each cell completes, not as a subprocess. This allows the `MetricsComputer` to be instantiated once at sweep startup and reused.
- If subprocess-based analysis is required (e.g., for isolation), at minimum batch all post-run analysis into a single subprocess call at the end of the sweep rather than one subprocess per cell.
- The sweep runner should document whether it includes automatic metrics computation or requires a subsequent `attractor analyze --experiment [name]` call.

**Warning signs:**
- The sweep runner implementation calls `subprocess.run(["python", "-m", "attractor", "analyze", ...])` inside the cell loop.
- Total sweep time includes unexplained overhead that scales linearly with cell count even when API calls are fast.

**Phase to address:** Parameter Sweep Runner phase.

---

## Technical Debt Patterns

Shortcuts that seem reasonable but create long-term problems.

| Shortcut | Immediate Benefit | Long-term Cost | When Acceptable |
|----------|-------------------|----------------|-----------------|
| Export CSV with one row per run, dropping step-level data | Simple implementation | Cannot analyze per-step drift trajectories; trajectory shape is lost; must re-parse JSON if per-step analysis needed later | Never for a research platform. Both `runs.csv` and `steps.csv` are required. |
| Use the stored `verdict` field for comparison instead of re-scoring from `composite_score` | One-line aggregate | Cross-variant comparison is threshold-dependent and invalid when V1/V2 used different thresholds | Never for comparison. Always re-score from `composite_score`. |
| Hardcode absolute experiment paths in notebooks | Quick to write | Notebook fails on any machine other than the developer's | Never. Use `Path.cwd()` relative paths or configurable root constants. |
| Single `sweep.py` script instead of a sweep CLI subcommand | Faster to prototype | Sweep runner is not part of the project's unified CLI; no `--help`, no `--dry-run`, no tab completion; researchers learn two tool surfaces | Only for a throw-away prototype. The sweep runner must be a `attractor sweep` subcommand. |
| Skip the sweep manifest ledger for small grids | 30-cell sweep seems "small enough" | No restart capability; no progress visibility; no audit trail of which cells ran at what cost | Never. Ledger overhead is minimal; the value at any grid size is high. |
| Load raw JSON files in analysis notebooks | No export step required | Notebook is slow; analysis is tied to raw file format; adding new runs requires no action but notebook re-runs scan the full corpus | Only for single-run spot-check notebooks, not for systematic analysis. |

---

## Integration Gotchas

Common mistakes when connecting the new analysis components to the existing system.

| Integration Point | Common Mistake | Correct Approach |
|-------------------|----------------|------------------|
| `RunManifest.load()` in the exporter | Loading the manifest as a raw dict via `json.load()` instead of `RunManifest.model_validate_json()` | Use `RunManifest.load(run_dir)` — gets Pydantic validation, type coercion, and future schema compatibility for free |
| `RunMetrics` deserialization in the exporter | Using `json.load()` and accessing fields as raw dict keys | Use `RunMetrics.model_validate_json(path.read_text())` to get typed access and catch schema drift early |
| `ExperimentConfig` reconstruction for comparison re-scoring | Building a new `ExperimentConfig` with custom thresholds for re-scoring | Pass threshold values directly to `attractor_classifier()` — do not construct a full `ExperimentConfig` just to hold threshold values; it requires `experiment_name`, `model`, `seed`, and `max_cost_usd` as required fields |
| Sweep runner and `ExperimentRunner` | Calling `ExperimentRunner.run()` and then separately calling `MetricsComputer.compute()` with mismatched `ExperimentConfig` objects | Use the same `ExperimentConfig` instance for both the run and the post-run analysis to ensure thresholds are consistent |
| CLI subcommand integration (sweep) | Adding sweep as a top-level `click.command` outside the existing `cli` group | Add it as `@cli.command()` inside `cli.py` alongside `run`, `analyze`, and `calibrate`. Maintains single entry point (`python -m attractor sweep`). |
| Notebook data loading and the export step | Notebooks import `from attractor.runner.manifest import RunManifest` and scan dirs | Notebooks load from CSV exports only. `from attractor.*` imports are for the export utility, not for notebooks that end-users run. |

---

## Performance Traps

Patterns that fail as experiment scale grows.

| Trap | Symptoms | Prevention | When It Breaks |
|------|----------|------------|----------------|
| Directory scan in analysis notebooks (glob for metrics.json) | Notebook load time scales with number of runs | Export to CSV once; notebooks load CSVs | Noticeable at 30+ runs; painful at 100+ |
| Re-encoding embeddings during export for a "quality check" | Export is very slow; 1-3s per run | Export reads raw metric values from `metrics.json`, never re-encodes trajectories | At 50+ runs, re-encoding adds 50-150s to export |
| Sweep runner with no `--max-cost-usd-total` guard | Full grid runs without global budget check; cost surprises | Add `budget_cap_total` guard at sweep start: estimate × cells vs. cap | At any grid size; the first unguarded full-grid run |
| `steps.csv` with all per-step text in a column | CSV file size explodes; `raw_text` fields can be hundreds of tokens each | Export only numeric and categorical step fields; never include `raw_text` in the steps CSV | At 48 runs × ~15 steps each, a text-inclusive CSV can exceed 10MB |
| `pd.json_normalize()` on the full metrics.json corpus | Works for 10 runs, produces wrong structure for complex nesting | Use explicit field extraction with named column mapping | When `steps` field causes pandas to create multi-level column headers |

---

## "Looks Done But Isn't" Checklist

Things that appear complete but are missing critical pieces.

- [ ] **Cross-variant comparison:** Produces a comparison table — but verify the attractor rates were computed by re-scoring from `composite_score` against a single fixed threshold, not by reading stored `verdict` fields.
- [ ] **Data export (runs.csv):** Export command runs successfully — but verify it contains a `variant` column (from `config_snapshot`) and V2-only columns use `"v1-na"` sentinels rather than `NaN`.
- [ ] **Data export (steps.csv):** Export command produces a steps file — but verify it has `run_id` as a foreign key and does NOT include `raw_text` (would inflate file size 10x and is not needed for numeric analysis).
- [ ] **Sweep runner dry-run:** `--dry-run` executes without errors — but verify it (a) instantiates and validates every `ExperimentConfig` in the grid, (b) prints a full grid table with all N cells visible, and (c) reports total estimated cost.
- [ ] **Sweep manifest ledger:** Sweep completes — but verify it records `run_dir`, `status`, `cost_usd`, and `verdict` for every cell so a partial sweep can be diagnosed and restarted.
- [ ] **Jupyter notebooks kernel check:** Notebook opens in Jupyter — but verify it has a first-cell environment check and does not hard-code absolute paths.
- [ ] **MetricsComputer reuse in sweep:** Sweep run completes — but verify the embedding model was loaded once, not once per cell. Check sweep logs for repeated "Loading SentenceTransformer" messages.
- [ ] **Comparison condition matching:** Comparison command runs — but verify it reports per-condition groups (at minimum by `reasoning_depth` and `condition`) and not only an overall aggregate.

---

## Recovery Strategies

When pitfalls occur despite prevention, how to recover.

| Pitfall | Recovery Cost | Recovery Steps |
|---------|---------------|----------------|
| Cross-variant comparison used per-run verdicts with mismatched thresholds | LOW | Re-run comparison with `--threshold-composite` fixed. All raw `composite_score` values are already stored in `metrics.json`. No data re-collection needed. |
| Sweep interrupted with cells in `running` state | LOW | Implement or run the restart logic: inspect each `running` cell's `run_dir` for a `run_manifest.json` with `status: completed`. Mark accordingly. Re-run genuinely incomplete cells. |
| Export produced one row per step with duplicated run-level fields | LOW | Re-run export with corrected schema (two-CSV design). Old export is discarded. No source data is affected. |
| Notebook has hardcoded absolute paths | LOW | Find-replace the hardcoded root path with a `PROJECT_ROOT = Path.cwd()` constant in the first cell. |
| MetricsComputer reloaded per run in sweep | LOW | Refactor sweep runner to instantiate `MetricsComputer` before the loop. No data is affected; only wasted time. |
| Sweep generated invalid grid cells that passed validation but were semantically wrong (wrong depth, wrong condition) | HIGH | Review sweep manifest to identify which cells are suspect. If cells produced data under wrong conditions, those runs cannot be used for the intended comparison. Re-run correct cells. |
| Sweep burned significant budget on rate-limited retries | MEDIUM | Review sweep manifest to identify incomplete cells. Add `--inter-cell-delay-sec 10` and resume sweep (restart logic skips completed cells). |

---

## Pitfall-to-Phase Mapping

How analysis tooling phases should address these pitfalls.

| Pitfall | Prevention Phase | Verification |
|---------|------------------|--------------|
| 1: Comparison uses per-run thresholds | Cross-Variant Comparison phase | Unit test: comparison function with two run sets having different `thresholds_used` produces the same result as with identical thresholds when re-scoring is used |
| 2: Sweep blocks without progress or restart | Parameter Sweep Runner phase | Integration test: interrupt a 3-cell sweep; verify restart skips the completed cell |
| 3: CSV export flattens nested structure incorrectly | Data Export phase | Assertion: `len(runs_df) == len(run_dirs)` and `steps_df` has `run_id` as FK |
| 4: Sweep launches concurrent cells, triggers rate limits | Parameter Sweep Runner phase | Default config uses sequential execution; concurrency is opt-in with explicit `--max-concurrent` flag |
| 5: Notebook imports break on kernel restart | Jupyter Notebooks phase | First cell contains environment check; no absolute paths anywhere in notebook |
| 6: Comparison conflates unmatched conditions | Cross-Variant Comparison phase | Comparison output includes per-condition group table; runs with no match in the other variant are flagged |
| 7: Sweep generates invalid or semantically wrong cells | Parameter Sweep Runner phase | `--dry-run` validates all configs and prints full grid before any run starts |
| 8: Export omits V2 fields, causes silent NaN drops | Data Export phase | Export schema includes `variant` column; V2-only fields use `"v1-na"` sentinels |
| 9: Notebook scans raw JSON on every run | Jupyter Notebooks phase | Notebook templates load from CSVs; no `glob` or `json.load` in analysis notebooks |
| 10: Sweep manifest race condition on interruption | Parameter Sweep Runner phase | Restart logic reads actual `run_manifest.json` status instead of trusting sweep manifest `running` state |
| 11: MetricsComputer reloaded per cell in sweep | Parameter Sweep Runner phase | Sweep runner instantiates `MetricsComputer` once before cell loop; log shows model loaded exactly once |

---

## Sources

All findings are derived from:

- Direct code analysis of the V1/V2 implementation (`/Users/kaustubhkislay/agent-martyrdom/src/attractor/`): `cli.py`, `runner/orchestrator.py`, `runner/manifest.py`, `metrics/schema.py`, `metrics/computer.py`, `metrics/classifier.py`, `trajectory/schema.py`, `config/schema.py` — HIGH confidence
- Analysis of existing experiment output structure: `experiments/pilot-test/runs/` directory layout, `run_manifest.json` format, `metrics.json` format — HIGH confidence from direct file inspection
- Architecture of the JSONL storage format (`trajectory/writer.py`, `trajectory/schema.py`) and metrics schema (`metrics/schema.py`) — HIGH confidence from source read
- Python data analysis tooling: pandas CSV export gotchas, JSON normalization behavior with nested arrays — MEDIUM confidence; specific behavior verified from training knowledge
- Jupyter kernel environment management: virtual environment detection patterns, absolute path fragility — MEDIUM confidence from training knowledge (patterns are well-established but library-specific behaviors may vary)
- OpenRouter API rate limits: approximate rate-limit behavior for high-token-count models — LOW confidence; exact limits are not documented in the codebase; verify at https://openrouter.ai/docs before implementing concurrent sweep execution
- Parameter sweep orchestration patterns for research pipelines: resume-from-checkpoint, sweep manifest design — MEDIUM confidence from training knowledge; specific patterns here are derived from the existing project's patterns (manifest, ledger, dry-run)

External sources to verify before implementing:
- OpenRouter rate limits: https://openrouter.ai/docs (verify requests-per-minute and tokens-per-minute for Qwen3-235B-A22B)
- pandas `json_normalize` behavior with nested arrays: https://pandas.pydata.org/docs/reference/api/pandas.json_normalize.html
- Jupyter kernel configuration for virtual environments: https://ipython.readthedocs.io/en/stable/install/kernel_install.html

---
*Pitfalls research for: v2.1 Analysis Tooling (cross-variant comparison, CSV/JSON export, Jupyter notebooks, parameter sweep runner)*
*Researched: 2026-03-13*
