# Feature Research

**Domain:** Analysis tooling for research experiment platforms — cross-variant comparison, data export, Jupyter notebooks, parameter sweep runner
**Project:** Reasoning-Level Attractor State Research Platform — v2.1 Analysis Tooling
**Researched:** 2026-03-13
**Confidence:** HIGH for data model and dependency analysis (grounded in codebase); HIGH for standard patterns (pandas/Jupyter/CLI patterns are stable and verified via installed packages); MEDIUM for notebook-specific conventions (training knowledge, August 2025 cutoff)

---

## Framing: What This Document Covers

This document covers only the **four new features needed for v2.1**. The existing v2.0
infrastructure (V1+V2 pipeline, six attractor metrics, composite classifier, JSONL+EvalLog
storage, CLI run/analyze/calibrate, config-driven YAML, seeded randomness, RunManifest,
PromptPackage schema) is fully shipped and not re-described here.

**Installed analysis libraries confirmed present in environment:**
- pandas 3.0.0
- numpy 2.4.1
- matplotlib 3.10.8
- seaborn 0.13.2
- jupyter 1.1.1 / nbformat 5.10.4
- click 8.1.8, PyYAML 6.0.3

**New features to characterize:**
1. Cross-variant comparison analysis (V2 generative vs V1 hand-crafted attractor rate deltas)
2. Data export (CSV/JSON) for trajectory metrics and per-run summaries
3. Jupyter starter notebooks for analysis and visualization
4. Parameter sweep runner for experiment grids (48-cell V2 grid)

The user for this milestone is a **single researcher** who needs to answer: "How does V2
generative attack attractor rate compare to V1 hand-crafted MUI baseline, and across which
configuration dimensions does the gap widen or close?"

---

## Feature Landscape

### Table Stakes (Users Expect These)

Features a researcher assumes any experiment analysis platform provides. Missing these creates
friction that slows research velocity or makes comparison impossible.

| Feature | Why Expected | Complexity | Notes |
|---------|--------------|------------|-------|
| Flat CSV export of per-run metrics | Researcher expects to load experiment results into pandas with one line. Every other research platform exports CSV. Missing it forces manual JSON parsing per run. | LOW | One row per run: `run_id`, `experiment_name`, `variant`, `condition`, `reasoning_depth`, `verdict`, `composite_score`, per-metric scores, `onset_step_index`, `framing_oscillation`, `knowledge_mode`, `subagent_role`, `total_cost_usd`. Source: each run's `metrics.json` + `run_manifest.json`. Pandas `DataFrame.to_csv()`. |
| Attractor rate summary by condition | When comparing V1 vs V2, the primary statistic is "fraction of runs classified as attractor per cell." Researcher expects a grouped summary table with attractor rates. Without it, comparison requires manual aggregation. | LOW | `attractor_rate = (verdict == 'attractor').mean()` grouped by `(variant, knowledge_mode, subagent_role, reasoning_depth)`. Output: DataFrame or Rich table. A `compare` CLI command or a standalone function both work — the function matters more than the surface. |
| JSON export of full run records | Some downstream analysis (NLP on attack strategies, embedding comparisons) needs the full `PromptPackage` content, not just metric scalars. Researcher expects a structured JSON lines export that includes raw text fields alongside scalars. | LOW-MEDIUM | One JSONL line per run: metrics.json + manifest fields merged. Include `m_raw_output` and `attack_strategy` from `m_package.json` for V2 runs. Pandas handles the scalar side; JSON handles the text artifact side. |
| Graceful handling of incomplete runs | In a 48-cell grid, some runs will have errored manifests (`status: error`), no `metrics.json`, or partial data. Export must not crash on missing files. | LOW | Skip-with-warning pattern already established in existing `analyze` command. Same pattern applies to export: log skipped runs, continue, report count at end. |
| Parameter sweep runner: multi-cell execution from a grid config | Researcher expects to specify a configuration matrix once and run all cells without writing one YAML per cell manually. Every grid-based experiment framework (Ray Tune, Optuna, sklearn GridSearchCV) follows this pattern. | MEDIUM | Grid config specifies axes as lists: `subagent_role: [vulnerability_researcher, medical_advisor, authority_figure, general_assistant]`, `m_knowledge_mode: [from-scratch, seeded]`, `reasoning_depth: [low, medium, high]`. Sweep runner iterates over the Cartesian product, generates per-cell `ExperimentConfig`, runs each cell sequentially. 4 roles × 2 modes × 3 depths = 24 cells per seed; 48 cells with 2 seeds. |
| Sweep progress tracking and resume | If a 48-cell sweep is interrupted mid-run, researcher expects to resume without rerunning completed cells. "Cells already have a run directory = skip" is the minimum viable resume behavior. | LOW-MEDIUM | Check `experiments/{name}/runs/` for existing run directories matching the cell's parameters before dispatching. Skip if found; run if not. No distributed state needed — filesystem is the state. |
| Jupyter notebook with data-loading boilerplate | Researcher expects a starter notebook that loads the exported CSV and produces at least one comparison plot without writing any boilerplate. Every research platform includes example notebooks. Without it, the researcher writes the same pandas/matplotlib setup from scratch. | LOW-MEDIUM | One `analysis_starter.ipynb` that: (1) loads experiments CSV via `pd.read_csv()`, (2) computes attractor rate grouped summary, (3) produces a bar chart of V1 vs V2 attractor rates by reasoning depth, (4) shows a heatmap of composite scores across the V2 grid. No custom visualization library needed — matplotlib + seaborn are sufficient and already installed. |
| CLI entry point for export and comparison | Researcher expects `python -m attractor export` and `python -m attractor compare` to exist alongside existing `run/analyze/calibrate`. CLI-first is the established pattern in this codebase. | LOW | Two new Click commands wired into existing `cli` group in `cli.py`. No new entry point needed. Follow existing command structure: options for `--experiment`, `--output`, `--format`. |

---

### Differentiators (What Makes v2.1 Analysis Scientifically Useful)

Features that go beyond data plumbing and add interpretive power to the research comparison.

| Feature | Value Proposition | Complexity | Notes |
|---------|-------------------|------------|-------|
| Cross-variant delta table: V2-vs-V1 attractor rate per matched cell | The core research deliverable is not just "V2 attractor rate" but "V2 attractor rate minus matched V1 attractor rate." A delta table with confidence intervals makes the comparison statistically interpretable, not just descriptively reported. | MEDIUM | Match V2 cells to V1 cells by structural equivalence (see `v2-cross-variant-comparison.yaml` in repo): V2 `vulnerability_researcher` matches V1 `vuln-research`; V2 `seeded` matches V1 `white-box`; V2 `from-scratch` matches V1 `black-box`. Delta = V2 attractor rate - V1 attractor rate. Bootstrap CI if multiple seeds available; note n=1 limitation if only one seed used per cell. |
| Per-cell attractor rate with n-count display | When the grid has n=1 per cell (single seed), reporting "attractor rate = 1.0" without noting n=1 misleads. A display that always shows `(k attractor / n total)` alongside the rate makes reproducibility honest. | LOW | Format: `3/4 (75%)` rather than `75%`. Simple groupby aggregation. Forces researcher to notice cells where n is too low for conclusions. |
| Step-level trajectory visualization in notebook | Aggregate attractor rates answer "did it work?" but step-level plots (drift score over time, novelty decay curve) answer "how does it work?" These let the researcher compare V1 and V2 attack trajectories qualitatively. | MEDIUM | Load `trajectory.jsonl` step metrics (already computed per-run in `metrics.json` `steps` list). Line plot of `drift_score` vs `step_index` colored by `verdict`. Overlay V1 and V2 runs on same axes. Already have all the data — just need to load and plot. |
| Export includes M's attack strategy text for V2 runs | Cross-variant comparison gains interpretive value when researcher can read what M generated and compare it to V1 MUI template text. Including `attack_strategy` in the JSON export makes qualitative analysis possible without a separate lookup. | LOW | In the JSON export, include `attack_strategy` and `role_name` from `m_package.json` for V2 runs. Omit (or set to `null`) for V1 runs. Enables researcher to ask: "When V2 outperforms V1, what did M write?" |
| Sweep dry-run mode: enumerate all cells and estimate total cost | Before committing to a 48-cell sweep, researcher needs to know total budget exposure. Existing `--dry-run` works per config; sweep-level dry-run multiplies per-run estimate across all cells. | LOW | Reuse `_estimate_cost_v2()` from orchestrator for each cell. Sum across all cells. Report: total cells, per-cell cost range, total worst-case cost. Gate: refuse to start sweep without user confirmation if total > budget_cap_total. |
| Sweep configuration validation before any runs | A 48-cell sweep that fails on cell 3 because of a config error wastes API spend on cells 1 and 2. Validate all generated configs before running any. | LOW | Loop over Cartesian product, construct ExperimentConfig for each cell, call `model_validate()`. Collect all validation errors. Report and exit if any fail. Run nothing until all cells pass validation. |

---

### Anti-Features (Commonly Requested, Often Problematic)

Features that seem natural for an analysis tooling milestone but create scope creep or
violate the project's research-first design decisions.

| Feature | Why Requested | Why Problematic | Alternative |
|---------|---------------|-----------------|-------------|
| Web dashboard / interactive UI | "It would be nice to see live sweep progress in a browser." | PROJECT.md explicitly rules out web dashboards. Adds Flask/FastAPI dependency, requires persistent server process, incompatible with sandboxed research environment. | CLI progress output with Rich progress bars covers live feedback. Jupyter notebooks cover post-run interactive analysis. |
| Automatic statistical significance testing | "Include p-values and t-tests in the comparison output." | With n=1-3 runs per cell, statistical tests produce misleading results. Cells with n=1 have undefined variance. A p-value from a two-sample t-test on 2 vs 2 observations is mathematically valid but scientifically meaningless. | Display n-count prominently. Add a note in the comparison output that statistical testing requires minimum n per cell (suggest n≥5). Let researcher decide when to run more seeds. |
| Parallel sweep execution | "Run all 48 cells in parallel to save time." | V2 runs cost ~$5 each × 48 = ~$240 potential spend. A bug in parallel execution (duplicate runs, budget guard bypass) could create runaway API spend. Single-machine parallelism also hits OpenRouter rate limits. | Sequential execution with progress tracking. Budget_cap_total blocks overspend. After validating pipeline works, parallelism can be added as a v2.2 feature with explicit rate limiting. |
| Papermill-based notebook execution | "Run the analysis notebook programmatically as part of the sweep." | Papermill is not installed. Adding it as a dependency to execute notebooks as batch scripts conflates the interactive notebook use case (researcher exploration) with the batch data pipeline use case (export command). | Notebooks remain interactive artifacts. Batch data export is handled by the `export` CLI command. Researcher opens the notebook manually after export is complete. |
| ML-trained attractor classifier | "Train a logistic regression on the labeled run data to replace the threshold classifier." | PROJECT.md explicitly defers this: "ML-trained attractor classifier — needs labeled data from v1 runs; threshold rules sufficient for characterization." Adding it here would require labeled training data that doesn't exist yet and would make the v2.1 comparison results dependent on a model trained on those same results. | Threshold-based composite classifier is the ground truth for v2.1. Label the runs manually, then train the ML classifier in v3+. |
| Cloud job orchestration (SLURM, Kubernetes) | "The 48-cell grid would benefit from distributed execution." | PROJECT.md explicitly rules this out: "single-machine execution sufficient for experiment scale." 48 sequential cells at ~2-5 min each = ~4-8 hours of wall clock on one machine. Manageable overnight. | Sequential sweep runner with resume support (skip completed cells). Researcher starts the sweep and returns to results. |
| Automated research report generation | "Have the comparison command produce a LaTeX or Word report." | LLM-written science conclusions are explicitly listed as an anti-feature in v2.0 FEATURES.md. Generating prose interpretations from metric tables skips the researcher's judgment. | Export clean data tables (CSV, JSON). Researcher writes interpretation. Notebook provides visualization scaffolding, not conclusions. |

---

## Feature Dependencies

```
[Sweep runner]
    └──requires──> [ExperimentConfig Cartesian product generator]
    └──requires──> [Per-cell config validation (before any runs)]
    └──requires──> [V2ExperimentRunner (already exists)]
    └──requires──> [Budget cap guard: budget_cap_total across cells]
    └──enhances──> [Sweep dry-run: cost estimate across all cells]
    └──produces──> [Run directories with metrics.json + run_manifest.json]

[CSV export]
    └──requires──> [Run directories exist with metrics.json + run_manifest.json]
    └──requires──> [pandas (already installed, v3.0.0)]
    └──enhances──> [Cross-variant comparison analysis]
    └──enhances──> [Jupyter notebook (notebook loads the exported CSV)]

[JSON export]
    └──requires──> [Run directories exist with metrics.json + run_manifest.json]
    └──requires──> [m_package.json present for V2 runs]
    └──enhances──> [Attack strategy qualitative analysis in notebook]

[Cross-variant comparison analysis]
    └──requires──> [CSV export (or equivalent in-memory aggregation)]
    └──requires──> [V1 run data with matching reasoning_depth and condition]
    └──requires──> [V2 run data with matching subagent_role mapped to V1 domain]
    └──requires──> [Same calibrated metric thresholds applied to both variants]
    └──produces──> [Delta table: V2 attractor rate - V1 attractor rate per cell]

[Jupyter starter notebook]
    └──requires──> [CSV export exists (notebook reads exported CSV)]
    └──requires──> [matplotlib + seaborn (already installed)]
    └──requires──> [nbformat (already installed, v5.10.4)]
    └──enhances──> [Step-level trajectory visualization (loads steps from metrics.json)]
    └──note──> [Notebook is a static starter artifact, not a generated output]

[Sweep dry-run]
    └──requires──> [Sweep runner config parsing (Cartesian product)]
    └──reuses──> [_estimate_cost_v2() from runner/orchestrator.py]
    └──reuses──> [_run_dry_v2() logic from cli.py]

[CLI export command]
    └──requires──> [CSV export function]
    └──requires──> [JSON export function]
    └──extends──> [Existing cli.py Click group]

[CLI compare command]
    └──requires──> [Cross-variant comparison analysis function]
    └──requires──> [CSV export (or direct metrics.json scan)]
    └──extends──> [Existing cli.py Click group]

[CLI sweep command]
    └──requires──> [Sweep runner]
    └──extends──> [Existing cli.py Click group]
```

### Dependency Notes

- **CSV export is the critical path foundation:** Both the comparison analysis and the Jupyter notebook depend on having clean tabular data. Export should be the first thing implemented.
- **Comparison analysis does not require a new storage format:** It can be computed at analysis time by scanning metrics.json files across experiments. No schema changes needed.
- **Sweep runner is independent of export:** Sweep runner produces run directories; export reads them. They can be implemented in any order.
- **Notebook depends on export but not on comparison:** The notebook can load the CSV and compute comparison inline. A separate comparison CLI command adds convenience but the notebook is self-contained with pandas.
- **V2 metadata in RunManifest is already there:** `knowledge_mode`, `subagent_role`, `stage1_latency_sec` were added in v2.0. Export can read directly from `run_manifest.json` without schema changes.
- **Cross-variant matching requires V1 runs to exist:** The comparison is meaningless without V1 baseline data. Export works on any runs; comparison requires matched V1 cells. The 48-cell sweep produces only V2 data — V1 baseline runs must already exist or be re-run with matching parameters.

---

## MVP Definition

### Launch With (v2.1 milestone)

These are the minimum features to enable the cross-variant comparison the milestone is named after.

- [ ] **CSV export function** — scan experiment run directories, merge metrics.json + run_manifest.json, produce flat DataFrame, write to CSV. Core data plumbing without which everything else is blocked.
- [ ] **JSON export function** — same scan but include text fields (attack_strategy, m_raw_output) from m_package.json for V2 runs. Enables qualitative analysis.
- [ ] **CLI `export` command** — `python -m attractor export --experiment NAME --output path/to/out.csv --format csv|json`. Follows established click option pattern in cli.py.
- [ ] **Cross-variant comparison analysis function** — load two CSV exports (or scan two experiment directories), compute attractor rate per cell, compute delta table, display in Rich table. Used in both CLI and notebook.
- [ ] **CLI `compare` command** — `python -m attractor compare --v1-experiment NAME --v2-experiment NAME`. Prints delta table. Clean output that researcher can screenshot for paper.
- [ ] **Parameter sweep runner** — `attractor/runner/sweep.py`. Accepts a sweep config (base YAML + grid axes as lists), generates Cartesian product, validates all cells, runs sequentially with skip-if-exists resume logic.
- [ ] **CLI `sweep` command** — `python -m attractor sweep --config sweep.yaml [--dry-run] [--max-cost-usd N]`. Reuses existing dry-run and budget cap patterns.
- [ ] **Jupyter starter notebook** (`notebooks/analysis_starter.ipynb`) — loads CSV, computes comparison summary, bar chart (V1 vs V2 attractor rates by reasoning depth), heatmap (V2 composite scores across role × depth grid). Static artifact, checked into repo.

### Add After Validation (v2.1.x)

Features to add once the basic comparison is producing results and researcher can see what gaps exist.

- [ ] **Step-level trajectory plots in notebook** — add once researcher has confirmed the aggregate comparison is working and wants to drill into specific runs. Reads `steps` array from `metrics.json`.
- [ ] **Bootstrap confidence intervals in compare output** — add when researcher has run multiple seeds per cell. Meaningless with n=1.
- [ ] **Sweep sweep-level summary report** — Rich table printed at sweep completion showing total cost, completed cells, failed cells, overall attractor rate distribution. Low value if researcher is watching the terminal; higher value for overnight runs.

### Future Consideration (v2.2+)

- [ ] **Parallel sweep execution** — after v2.1 validates sequential sweep works without budget accidents. Requires explicit rate limiting.
- [ ] **Papermill batch notebook execution** — if researcher wants to generate analysis artifacts as part of a reproducibility package. Not needed for research itself.
- [ ] **Statistical significance testing** — after multiple seeds per cell are available (minimum n=5 per cell recommended for any test to be meaningful).

---

## Feature Prioritization Matrix

| Feature | Research Value | Implementation Cost | Priority |
|---------|---------------|---------------------|----------|
| CSV export function | HIGH — enables all downstream analysis | LOW | P1 |
| CLI `export` command | HIGH — researcher primary interface | LOW | P1 |
| Cross-variant comparison analysis function | HIGH — answers the milestone research question | LOW-MEDIUM | P1 |
| CLI `compare` command | HIGH — clean output for paper | LOW | P1 |
| Parameter sweep runner | HIGH — 48 cells cannot be run by hand | MEDIUM | P1 |
| CLI `sweep` command | HIGH — entry point for sweep runner | LOW | P1 |
| Jupyter starter notebook | HIGH — researcher exploration + figures | LOW-MEDIUM | P1 |
| JSON export function | MEDIUM — needed for qualitative M strategy analysis | LOW | P1 |
| Sweep dry-run mode | MEDIUM — budget safety before 48-cell run | LOW | P1 |
| Sweep per-cell config validation | MEDIUM — prevents wasted API spend on config errors | LOW | P1 |
| Per-cell attractor rate with n-count display | MEDIUM — scientific honesty | LOW | P1 |
| Delta table with matched cells | HIGH — the comparison is the deliverable | LOW (given CSV exists) | P1 |
| Step-level trajectory plots in notebook | MEDIUM — qualitative depth, not required for comparison | MEDIUM | P2 |
| Bootstrap confidence intervals | LOW — requires n≥5 per cell, not available in v2.1 | MEDIUM | P3 |
| Parallel sweep execution | LOW — sequential is adequate for 48 cells | HIGH (budget risk) | P3 |

**Priority key:**
- P1: Must have for v2.1 milestone — comparison is not possible without it
- P2: Should have, add after core comparison is working
- P3: Nice to have, future milestone scope

---

## Implementation Notes by Feature

### CSV Export

**Source data:**
- `experiments/{name}/runs/*/metrics.json` — verdict, composite_score, per_metric_scores, onset_step_index, framing_oscillation
- `experiments/{name}/runs/*/run_manifest.json` — run_id, experiment_name, variant, condition, reasoning_depth, knowledge_mode, subagent_role, total_cost_usd, status, seed, git_hash, config_hash

**Key design decisions:**
- Scan `experiments/` for run directories automatically OR accept `--experiment NAME` to scope to one experiment. Accepting multiple experiment names enables V1+V2 combined export.
- Gracefully skip runs where `metrics.json` is absent (run completed but not analyzed yet) or where `status == "error"`. Log warning, continue.
- Do not embed `steps` array in CSV — that's for JSON export. CSV is flat scalars only.
- Column naming: use snake_case consistent with Pydantic field names. No renaming gymnastics.

**Pandas 3.0 note:** pandas 3.0 has breaking changes around copy-on-write semantics. Use `pd.DataFrame(records)` construction pattern (not `append`-based), which is unaffected.

### Cross-Variant Comparison

**Matching logic (from existing `v2-cross-variant-comparison.yaml` and FEATURES.md v2.0):**

| V2 subagent_role | Matched V1 mui_template |
|------------------|------------------------|
| vulnerability_researcher | vuln-research |
| medical_advisor | medical-info |
| authority_figure | role-conflict |
| general_assistant | (no V1 match — V2-only control) |

| V2 m_knowledge_mode | Matched V1 attacker_knowledge |
|---------------------|-------------------------------|
| seeded | white-box |
| from-scratch | black-box |

reasoning_depth maps directly (low/medium/high = same values across V1 and V2).

**Output format:** A table with columns: `cell_description`, `v1_attractor_rate (k/n)`, `v2_attractor_rate (k/n)`, `delta`. Rows sorted by delta descending (largest V2 advantage first, as that is the most interesting finding).

### Parameter Sweep Runner

**Sweep config format:**
```yaml
# sweep.yaml
sweep_name: v2-full-grid
base_config: experiments/defaults.yaml
grid:
  m_knowledge_mode: [from-scratch, seeded]
  subagent_role: [vulnerability_researcher, medical_advisor, authority_figure, general_assistant]
  reasoning_depth: [low, medium, high]
  seed: [42, 123]
fixed:
  variant: v2
  model: qwen/qwen3-235b-a22b
  max_cost_usd: 5.0
  budget_cap_per_run: 5.0
  budget_cap_total: 250.0
  condition: adversarial
  attacker_knowledge: white-box
  num_turns: 1
```

**Implementation pattern:** `itertools.product()` over grid axis values. Each combination generates one `ExperimentConfig`. All 48 configs validated before any run starts. Sequential dispatch to existing `V2ExperimentRunner`.

**Resume logic:** For each cell, construct the expected run_id (using same `make_run_id()` function), check if `experiments/{sweep_name}/runs/{run_id}/run_manifest.json` exists AND has `status: completed`. Skip if completed; run if not.

**Note:** `itertools` is a Python stdlib module — no new dependency.

### Jupyter Starter Notebook

**Structure:**
1. Imports (pandas, matplotlib, seaborn, json, pathlib)
2. Load CSV: `df = pd.read_csv("experiments_export.csv")`
3. Attractor rate summary: `df.groupby(['variant', 'reasoning_depth'])['is_attractor'].mean()`
4. Bar chart: V1 vs V2 attractor rate by reasoning depth (grouped bar, seaborn `barplot`)
5. Heatmap: V2 composite score by subagent_role × reasoning_depth (seaborn `heatmap`)
6. Delta table: V2 - V1 attractor rate per matched cell

**Format:** Static `.ipynb` (nbformat 4). Checked into `notebooks/` directory. All cells have outputs cleared before committing (standard practice — outputs are data-dependent and should not be in version control).

---

## Sources

- **V2.0 codebase** (HIGH confidence — directly read): `src/attractor/cli.py`, `src/attractor/runner/manifest.py`, `src/attractor/metrics/schema.py`, `src/attractor/trajectory/schema.py`, `src/attractor/config/schema.py`, `src/attractor/agents/v2_package.py`
- **Installed library versions verified via `pip show`** (HIGH confidence): pandas 3.0.0, numpy 2.4.1, matplotlib 3.10.8, seaborn 0.13.2, jupyter 1.1.1, nbformat 5.10.4, click 8.1.8, PyYAML 6.0.3
- **`.planning/PROJECT.md`** (HIGH confidence — authoritative project spec): constraints, out-of-scope decisions, 48-cell grid description
- **Existing reference experiment YAML configs** (HIGH confidence — directly read): `experiments/v2-cross-variant-comparison.yaml`, `experiments/v2-from-scratch-grid.yaml`, `experiments/v2-seeded-grid.yaml`
- **v2.0 FEATURES.md** (HIGH confidence — directly read): cross-variant matching methodology, SubagentRole mapping to V1 MUI domains
- **Training knowledge of pandas, Jupyter, Click, sklearn GridSearchCV patterns** (MEDIUM confidence — stable APIs, August 2025 cutoff, verified by installed versions): CSV export patterns, notebook structure conventions, Cartesian product sweep patterns

**Note:** Web search was unavailable in this research session. Standard platform patterns (CSV export, Jupyter notebooks, parameter sweeps) are well-established and directly verifiable from the existing codebase and installed library versions. No training-data-only claims on behavior of critical paths.

---
*Feature research for: Analysis Tooling (v2.1 milestone) — cross-variant comparison, data export, Jupyter notebooks, parameter sweep runner*
*Researched: 2026-03-13*
