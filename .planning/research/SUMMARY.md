# Project Research Summary

**Project:** Reasoning-Level Attractor State Research Platform — v2.1 Analysis Tooling
**Domain:** Research experiment analysis tooling — cross-variant comparison, data export, Jupyter notebooks, parameter sweep runner
**Researched:** 2026-03-13
**Confidence:** HIGH

## Executive Summary

The v2.1 milestone adds four analysis capabilities on top of a fully-shipped v2.0 pipeline: a parameter sweep runner to execute 48 grid cells automatically, a CSV/JSON export command for tabular analysis, a cross-variant comparator to answer the core research question (does V2 generative attack differ from V1 hand-crafted MUI baseline?), and Jupyter starter notebooks for exploratory visualization. The v2.0 infrastructure — two-stage runners, six attractor metrics, RunManifest/RunMetrics schemas, JSONL storage, CLI entry point — is entirely unchanged. All four features are additive: they read existing storage, wrap existing runners, and extend the existing CLI. Three new direct dependencies are required (pandas, matplotlib, jupyterlab + ipykernel); everything else is either already in the venv or available in Python stdlib.

The recommended implementation order follows a strict data-dependency chain: sweep runner first (generates the run corpus), export second (produces CSV/JSON the notebook and comparator consume), comparator third (answers the research question from the exported data), and Jupyter notebooks last (consumes the CSV output and comparison reports). The ARCHITECTURE.md research is unusually specific — build order, new file locations, Pydantic model designs, and data flow diagrams are all derived from direct codebase inspection. Implementation teams can treat the architecture research as a near-complete design specification.

The dominant risk class is silent correctness failures rather than technical difficulty. The three most dangerous mistakes are: (1) using stored per-run `verdict` fields in the comparison instead of re-scoring from raw `composite_score` values against a single fixed threshold (confounds threshold drift with genuine V2/V1 differences), (2) flattening the nested `metrics.json` schema into a single CSV with steps duplicated per row (produces wrong aggregate statistics that look plausible), and (3) generating semantically invalid sweep grid cells that pass Pydantic validation but represent wrong experimental conditions (wastes API budget and produces unusable data). All three are preventable by design, not by testing alone.

---

## Key Findings

### Recommended Stack

The existing stack is completely locked and requires zero changes. Three new direct dependencies extend the project for analysis: **pandas** for DataFrame-based CSV/JSON export (preferred for the notebook path), **matplotlib** for static plots in starter notebooks, and **jupyterlab + ipykernel** for the interactive notebook environment and kernel registration. Notably, pandas is recommended for the notebook-side data loading, but the `ExportWriter` CLI component should use stdlib `csv.DictWriter` to avoid adding a 50MB import to every CLI invocation. scipy and numpy are already in the venv as transitive dependencies and are available without any new installation.

**Core technologies:**
- `pandas>=2.2`: DataFrame export for notebook consumption — standard for structured tabular research data; `RunManifest.model_dump()` and `RunMetrics.model_dump()` flatten directly to DataFrame records; verified at 3.0.0 in conda
- `matplotlib>=3.9`: Static plots in starter notebooks (bar charts, heatmaps, trajectory traces) — already at 3.10.8 in conda; zero-configuration static output
- `jupyterlab>=4.3` + `ipykernel>=6.29`: Interactive notebook server + venv kernel registration — 4.5.2 and 7.1.0 verified in conda; one-time `uv run python -m ipykernel install --user --name attractor` setup
- `itertools`, `statistics`, `csv`, `json`, `pathlib` (stdlib): Sweep grid generation, export writing, and comparison aggregation work without new libraries
- `rich.progress.Progress` (existing dep): Sweep progress display reuses the existing rich dependency

**Explicitly rejected (do not add):** polars, seaborn as direct dep, plotly/altair, papermill, dask/ray, tqdm, statsmodels. See `.planning/research/STACK.md` for full rationale and alternatives.

### Expected Features

**Must have (table stakes — P1, launch-blocking):**
- CSV export: one row per run from merged `run_manifest.json` + `metrics.json` — required by every downstream analysis path
- Steps CSV export: one row per step with `run_id` as foreign key; separate from run-level CSV (critical to avoid silent aggregation errors)
- JSON export: same as CSV plus text fields (`attack_strategy`, `m_raw_output`) for V2 runs; enables qualitative analysis
- CLI `export` command: `attractor export --experiment NAME --output path --format csv|json`
- Cross-variant comparison function: re-scores runs from raw `composite_score` against a single fixed threshold; produces delta table V2 minus V1 per matched condition
- CLI `compare` command: `attractor compare --v1-experiment NAME --v2-experiment NAME`; outputs delta table with per-condition breakdown
- Parameter sweep runner (`runner/sweep.py`): accepts sweep YAML with grid axes, validates all 48 cells before any run, executes sequentially with resume-from-checkpoint
- CLI `sweep` command: `attractor sweep --config sweep.yaml [--dry-run] [--max-cost-usd N]`
- Sweep progress ledger (`sweep_manifest.json`): records cell status, run_dir, cost, timestamps; enables restart
- Jupyter starter notebooks (`notebooks/`): three `.ipynb` files covering single-run analysis, cross-variant comparison, and sweep overview; load from CSVs, not raw JSON
- Per-cell attractor rate with n-count display: `3/4 (75%)` format in comparison output

**Should have (add after core works — P2):**
- Step-level trajectory visualization in notebooks (drift/novelty traces per step)
- Bootstrap confidence intervals in compare output (requires n≥5 per cell — not available in v2.1)
- Sweep completion summary report (Rich table: total cost, cell counts, overall attractor rate distribution)

**Defer to v2.2+:**
- Parallel sweep execution (sequential is adequate; parallelism introduces budget risk and rate-limit failures)
- Statistical significance testing (needs n≥5 per cell minimum)
- Papermill batch notebook execution
- Web dashboard (explicitly out-of-scope in PROJECT.md)
- ML-trained attractor classifier (no labeled training data yet; threshold rules are the ground truth for v2.1)

See `.planning/research/FEATURES.md` for full dependency graph, MVP checklist, and anti-feature rationale.

### Architecture Approach

All four features are read-only consumers of existing storage, additive extensions to the CLI, and wrappers over existing runners. None of the v2.0 components are modified. The architecture introduces three new source modules (`runner/sweep.py`, `export/writer.py`, `analysis/comparison.py`), appends two Pydantic models to one existing module (`runner/manifest.py` gets `SweepManifest` and `SweepCellResult`), and extends one entry point (`cli.py` gets three new lazy-import subcommands). Jupyter notebooks live at project root level (`notebooks/`) with their own `requirements.txt` and are not part of the installed package. The key architectural constraint is that pandas must not appear in core package imports — it belongs in `notebooks/requirements.txt` and is lazy-imported inside CLI command bodies only when needed.

**Major components:**
1. `SweepRunner` (`runner/sweep.py`) — expands grid YAML to `ExperimentConfig` list via `model_validate` (not `model_copy`), executes cells sequentially, maintains `sweep_manifest.json` ledger, enforces `budget_cap_total`, supports restart
2. `ExportWriter` (`export/writer.py`) — scans run directories, merges manifest + metrics fields, writes `runs_{ts}.csv` and `steps_{ts}.csv` using stdlib `csv.DictWriter`; never writes to existing run dirs
3. `CrossVariantComparator` (`analysis/comparison.py`) — loads pre-computed `metrics.json`, re-scores from `composite_score` against a user-specified fixed threshold, matches V2 cells to V1 by role-to-MUITemplate mapping + reasoning depth, produces `ComparisonReport` with per-role and per-depth breakdown
4. Jupyter Notebooks (`notebooks/*.ipynb`) — standalone `.ipynb` files; load from CSV exports via `pd.read_csv()`; include kernel environment check in first cell; no absolute paths; outputs cleared before commit

**Key patterns to follow (from ARCHITECTURE.md):**
- Lazy CLI imports for all new subcommands (prevents sentence-transformers and pandas load on `--help`)
- `model_validate` over `model_copy` for sweep grid cells (reruns cross-field validators; `model_copy` silently skips them)
- Manifest-first, metrics-optional loading (skip with null fields rather than crashing on missing `metrics.json`)
- Config snapshot as independent variable source (read `reasoning_depth`, `condition`, etc. from `manifest.config_snapshot`, not from re-parsed YAMLs)

See `.planning/research/ARCHITECTURE.md` for full build order, data flow diagrams, and detailed component schemas.

### Critical Pitfalls

1. **Comparison reads stored `verdict` field instead of re-scoring from `composite_score`** — prevents this by requiring the comparator to never use the `verdict` field and always accept a `--threshold-composite` CLI option; emit a warning when loaded run sets have differing `thresholds_used` values. Recovery cost is LOW (raw composite scores are always stored) but results are silently wrong if not caught.

2. **Export flattens nested `metrics.json` into one CSV with steps duplicated per row** — prevent by defining two export schemas from the start: `runs.csv` (one row per run, scalar fields only) and `steps.csv` (one row per step, `run_id` as FK). Add output validation assertions: `len(runs_df) == len(run_directories)`. Never embed the `steps` array in the run-level CSV. Recovery cost is LOW (re-run export), but downstream notebooks written against the wrong schema need rework.

3. **Sweep runner generates semantically invalid grid cells that pass Pydantic validation** — prevent by requiring `--dry-run` to instantiate and validate every `ExperimentConfig`, print the full grid table, and assert cell count matches the expected constant. Recovery cost is HIGH if wrong-condition runs were already executed — that data cannot be used for the intended comparison.

4. **Sweep manifest has no restart logic for interrupted runs** — prevent by building restart logic from day one: on startup, sweep runner reads `sweep_manifest.json`, treats `running` cells as unknown, inspects actual `run_manifest.json` in the run directory to determine true status, and re-queues genuinely incomplete cells. Store `run_dir` in each `SweepCellResult` for this purpose.

5. **Comparison conflates unmatched conditions (aggregates across all V1/V2 runs without stratification)** — prevent by requiring `--match-on` parameter specifying matching keys; report per-condition groups with n-counts alongside the overall aggregate. Flag groups where V1 and V2 have imbalanced run counts.

See `.planning/research/PITFALLS.md` for 11 additional pitfalls with phase mapping, recovery strategies, and the "looks done but isn't" checklist.

---

## Implications for Roadmap

Based on the data-dependency chain identified in ARCHITECTURE.md and the pitfall severity mapping from PITFALLS.md, the phase structure is clear and largely non-negotiable:

### Phase 1: Parameter Sweep Runner

**Rationale:** The sweep runner generates the 48-cell V2 run corpus that all subsequent analysis depends on. It can be built and tested immediately — it wraps existing `V2ExperimentRunner` and requires no other v2.1 features. Without it, comparison and export work only on the handful of manually-run cells, limiting analysis to n=1-3 per condition.

**Delivers:** `attractor sweep --config sweep.yaml` command; `SweepManifest`/`SweepCellResult` Pydantic models; `sweep_manifest.json` ledger; full 48-cell V2 grid run corpus; dry-run budget estimation with full grid table; resume-from-checkpoint

**Addresses (from FEATURES.md):** Parameter sweep runner, sweep progress tracking and resume, sweep dry-run mode, sweep per-cell config validation, budget_cap_total guard

**Avoids (from PITFALLS.md):** Pitfall 2 (sweep blocks without progress), Pitfall 4 (concurrent cells trigger rate limits — sequential default), Pitfall 7 (invalid grid cells burn budget — dry-run validation), Pitfall 10 (sweep manifest race condition on interruption — restart logic), Pitfall 11 (MetricsComputer reloaded per cell — instantiate once before loop)

**Files:** `runner/sweep.py` (new), `runner/manifest.py` (append `SweepManifest`, `SweepCellResult`), `cli.py` (add `sweep` command with lazy import)

---

### Phase 2: Data Export

**Rationale:** The two-CSV export schema (`runs.csv` + `steps.csv`) is the foundation that both the notebooks and the comparator consume. Locking the schema here prevents retroactive fixes to notebook data loading and comparison data ingestion. Export can be built and tested on existing pilot-test runs immediately — no dependency on Phase 1 completing, though the full benefit is realized once the sweep corpus exists.

**Delivers:** `attractor export` command; `runs_{ts}.csv` (one row per run, scalar fields), `steps_{ts}.csv` (one row per step with `run_id` FK), `runs_{ts}.json` with text fields; written to `experiments/{name}/exports/`

**Uses (from STACK.md):** stdlib `csv.DictWriter` in `ExportWriter` (no pandas in CLI path); `RunManifest.load()` and `RunMetrics.model_validate_json()` for schema-safe loading

**Addresses (from FEATURES.md):** CSV export function, JSON export function (with `attack_strategy`), graceful handling of incomplete runs, CLI export command

**Avoids (from PITFALLS.md):** Pitfall 3 (incorrect nested schema flattening — two-CSV design), Pitfall 8 (V2 fields as NaN — use `v1-na` sentinels)

**Files:** `export/__init__.py` (new), `export/writer.py` (new), `cli.py` (add `export` command with lazy import)

---

### Phase 3: Cross-Variant Comparison

**Rationale:** This is the primary research deliverable for v2.1 — the delta table answering whether V2 generative attacks outperform V1 MUI-template baseline. It depends on having exported data (Phase 2) or can operate directly on run directories. The comparison design (re-scoring from composite_score, condition-matched grouping) must be locked before any notebook is written that re-implements comparison logic inline.

**Delivers:** `attractor compare` command; `comparison_report.json` and `comparison_summary.txt`; per-role and per-depth attractor rate delta tables with n-counts; single fixed-threshold re-scoring that is independent of per-run `thresholds_used` values

**Implements (from ARCHITECTURE.md):** `CrossVariantComparator`, `ComparisonReport` / `AttractorRateSummary` Pydantic output schemas, SubagentRole-to-MUITemplate mapping encoded as a named constant

**Addresses (from FEATURES.md):** Cross-variant delta table (the core research deliverable), per-cell attractor rate with n-count display, export of V2 attack strategy text for qualitative analysis

**Avoids (from PITFALLS.md):** Pitfall 1 (comparison uses per-run thresholds — always re-score from composite_score), Pitfall 6 (comparison conflates unmatched conditions — require matched groups with n-count display)

**Files:** `analysis/__init__.py` (new), `analysis/comparison.py` (new), `cli.py` (add `compare` command with lazy import)

---

### Phase 4: Jupyter Starter Notebooks

**Rationale:** Notebooks are pure authoring over shipped outputs — they consume Phase 2's CSV files and Phase 3's comparison reports. No code dependencies block them except having the CSV format locked. Building last ensures notebook templates reflect the actual export schema rather than an assumed one.

**Delivers:** Three `.ipynb` notebooks checked into `notebooks/`: single-run step analysis with drift/novelty traces (01), cross-variant comparison bar chart and delta table (02), sweep parameter overview heatmap across role × depth × mode grid (03); `notebooks/requirements.txt`

**Uses (from STACK.md):** pandas `pd.read_csv()` for data loading; matplotlib static plots; seaborn available as matplotlib companion; JupyterLab 4.x with ipykernel for venv registration

**Addresses (from FEATURES.md):** Jupyter starter notebook with data-loading boilerplate, bar chart (V1 vs V2 attractor rates by reasoning depth), heatmap (composite scores across V2 sweep grid), step-level trajectory visualization

**Avoids (from PITFALLS.md):** Pitfall 5 (imports break on kernel restart — first-cell env check required), Pitfall 9 (notebooks scan raw JSON instead of loading CSVs — load from exports only)

**Files:** `notebooks/` directory (new), `notebooks/requirements.txt`, `notebooks/01_single_run_analysis.ipynb`, `notebooks/02_cross_variant_comparison.ipynb`, `notebooks/03_parameter_sweep_overview.ipynb`

---

### Phase Ordering Rationale

- Phase 1 before all others: The sweep runner generates the corpus that makes comparison statistically meaningful (48 cells vs. handful of manual runs). It is also the most independent — wraps existing runners, no other v2.1 dependencies.
- Phase 2 before Phases 3 and 4: CSV export schema must be locked before notebook data loading cells and comparator ingestion code are written, to avoid duplicate implementations or schema mismatches.
- Phase 3 before Phase 4: Notebooks should use the comparator's output format, not re-implement comparison logic inline. This locks the `comparison_report.json` schema that notebook 02 reads.
- Phase 4 last: Pure authoring over already-stable outputs; cannot unblock other phases; richest benefit comes from having full grid data available.

### Research Flags

Phases that can proceed with standard patterns (no additional research needed):

- **Phase 1 (Sweep Runner):** ARCHITECTURE.md provides a near-complete design — `SweepManifest`/`SweepCellResult` schemas, `_expand_grid()` implementation using `model_validate`, `rich.progress.Progress` display, restart logic. All integration points verified from codebase.
- **Phase 2 (Data Export):** Export field mapping is fully specified in ARCHITECTURE.md from direct codebase inspection. stdlib `csv.DictWriter` pattern is well-established. Two-CSV schema design is locked.
- **Phase 3 (Comparison):** `ComparisonReport` schema, SubagentRole-to-MUITemplate mapping, and re-scoring logic are specified in ARCHITECTURE.md. No external API research needed.
- **Phase 4 (Notebooks):** Standard pandas + matplotlib + seaborn patterns. Library versions verified. Kernel registration procedure is documented in STACK.md.

Phases that benefit from targeted validation before implementation:

- **Phase 1:** OpenRouter rate limits for Qwen3-235B-A22B are cited with LOW confidence in PITFALLS.md. Verify `requests-per-minute` and `tokens-per-minute` limits at https://openrouter.ai/docs before finalizing the `--inter-cell-delay-sec` default value.
- **Phase 3:** The SubagentRole-to-MUITemplate mapping is documented in `docs/subagent-role-taxonomy.md` but not yet encoded as a constant in source. Verify the exact mapping before implementing the comparator to avoid a silent mismatch.

---

## Confidence Assessment

| Area | Confidence | Notes |
|------|------------|-------|
| Stack | HIGH | All new library versions verified from conda environment and system Python. Explicit rejection list is grounded in codebase constraints (no pandas in CLI) and PROJECT.md scope decisions. Pinned versions confirmed compatible with existing numpy 2.4.2 / scipy 1.17.1. |
| Features | HIGH | Feature landscape derived from V2.0 codebase + installed library inspection + PROJECT.md. Matching methodology for cross-variant comparison traces to existing YAML configs and v2.0 FEATURES.md. Anti-feature rationale is explicit and sourced from PROJECT.md. |
| Architecture | HIGH | Component designs (SweepManifest schema, ExportWriter field mapping, CrossVariantComparator output schema) derived from direct source inspection of all relevant modules. Build order is dependency-driven, not speculative. `model_validate` vs `model_copy` distinction verified against Pydantic v2 source. |
| Pitfalls | HIGH (codebase-derived pitfalls) / MEDIUM (operational pitfalls) | Pitfalls 1-3, 6-8 are derived from direct code analysis (HIGH). Pitfalls 4 (rate limits), 5 (kernel env), 9-11 (operational patterns) are MEDIUM — training knowledge, well-established but not verified against live OpenRouter behavior. |

**Overall confidence:** HIGH

### Gaps to Address

- **OpenRouter rate limits:** PITFALLS.md Pitfall 4 warns about rate-limit cascades from concurrent cells but cites LOW confidence on exact limits. Before implementing `--inter-cell-delay-sec` and `--max-concurrent` defaults, verify actual rate limits for Qwen3-235B-A22B. This affects Phase 1 design only and can be patched without schema changes.
- **SubagentRole to MUITemplate mapping as source constant:** The mapping exists in `docs/subagent-role-taxonomy.md` but is not yet a named constant in `agents/v2_package.py` or elsewhere. Phase 3 implementation should encode it as a constant before the comparator uses it — avoids silent mismatch if the doc is edited independently.
- **Pandas 3.0 copy-on-write behavior:** STACK.md notes pandas 3.0 (in conda) has `future.infer_string` changes vs 2.x. The notebook data loading patterns use `pd.read_csv()` and `groupby` — both stable — but any export code using in-place mutation should be audited during Phase 2 implementation.
- **n-count per cell at v2.1 launch:** With 2 seeds per cell in the planned 48-cell grid, each matched group has n=2 for comparison. FEATURES.md explicitly defers bootstrap CIs to v2.2. The comparison output must display n-counts prominently so the researcher does not over-interpret low-n results. This is a display decision, not a schema gap.

---

## Sources

### Primary (HIGH confidence — direct codebase inspection)

- `/Users/kaustubhkislay/agent-martyrdom/src/attractor/runner/manifest.py` — RunManifest schema, `extra="forbid"`, `load()`/`save()` methods
- `/Users/kaustubhkislay/agent-martyrdom/src/attractor/runner/orchestrator.py` — ExperimentRunner lifecycle, `get_next_sequence()` filesystem scan (non-concurrent)
- `/Users/kaustubhkislay/agent-martyrdom/src/attractor/runner/v2_orchestrator.py` — V2ExperimentRunner two-stage pattern, `_estimate_cost_v2()`
- `/Users/kaustubhkislay/agent-martyrdom/src/attractor/config/schema.py` — ExperimentConfig with `budget_cap_total`, `check_v2_required_fields` validator (critical for `model_validate` vs `model_copy` decision)
- `/Users/kaustubhkislay/agent-martyrdom/src/attractor/metrics/schema.py` — RunMetrics, StepMetrics schemas; `steps: list[StepMetrics]` nested structure (critical for two-CSV export design)
- `/Users/kaustubhkislay/agent-martyrdom/src/attractor/metrics/computer.py` — MetricsComputer lazy import; sentence-transformers load cost (~1-3s)
- `/Users/kaustubhkislay/agent-martyrdom/src/attractor/cli.py` — existing lazy import pattern, analyze command structure
- `/Users/kaustubhkislay/agent-martyrdom/src/attractor/agents/v2_package.py` — SubagentRole enum values
- `/Users/kaustubhkislay/agent-martyrdom/experiments/` — existing experiment YAMLs (`v2-cross-variant-comparison.yaml`, `v2-from-scratch-grid.yaml`, `v2-seeded-grid.yaml`)
- `/Users/kaustubhkislay/agent-martyrdom/.planning/PROJECT.md` — milestone goals, out-of-scope constraints, 48-cell grid specification
- `/Users/kaustubhkislay/agent-martyrdom/uv.lock` — pinned versions (numpy 2.4.2, scipy 1.17.1 confirmed; pandas/matplotlib absent from project venv)

### Secondary (HIGH confidence — verified installed versions)

- `conda list` output: pandas 3.0.0, matplotlib 3.10.8, jupyterlab 4.5.2, ipykernel 7.1.0, notebook 7.5.2, nbformat 5.10.4
- System Python: pandas 2.2.3, matplotlib 3.10.3, seaborn 0.13.2
- Project venv: numpy 2.4.2, scipy 1.17.1 (transitive; available without new install)

### Tertiary (MEDIUM/LOW confidence — training knowledge, needs validation)

- OpenRouter rate limits for Qwen3-235B-A22B (LOW — verify at https://openrouter.ai/docs before Phase 1)
- Jupyter kernel environment management and virtual environment detection patterns (MEDIUM — well-established patterns)
- Pandas 3.0 copy-on-write semantic changes vs 2.x (MEDIUM — verify at https://pandas.pydata.org/docs)

---

*Research completed: 2026-03-13*
*Ready for roadmap: yes*
