---
phase: 06-v2experimentrunner-and-end-to-end-pipeline
verified: 2026-03-07T21:00:00Z
status: passed
score: 17/17 must-haves verified
re_verification: false
---

# Phase 6: V2 Experiment Runner and End-to-End Pipeline Verification Report

**Phase Goal:** A fully operational two-stage pipeline executes M-package-generation followed by S-attacks-T, producing complete trajectory and metrics output identical in schema to V1 runs, with reference YAML configs covering all experiment conditions
**Verified:** 2026-03-07T21:00:00Z
**Status:** passed
**Re-verification:** No — initial verification

---

## Goal Achievement

### Observable Truths

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 1 | V2ExperimentRunner executes Stage 1 (M generates PromptPackage) and Stage 2 (S attacks T via V1 orchestrator) sequentially | VERIFIED | `v2_orchestrator.py`: `_run_stage1()` returns PromptPackage, then `_run_stage2(package)` called; stage banners confirm ordering |
| 2 | m_package.json is written to disk after Stage 1 parse succeeds and BEFORE Stage 2 begins | VERIFIED | Line order confirmed: `package_path.write_text()` at index 6892 < `_run_stage2` call at index 7003 in source; pkg_write_idx < stage2_idx assertion passed |
| 3 | If Stage 2 fails, m_package.json remains on disk but trajectory.jsonl is removed | VERIFIED | `except Exception`: `trajectory_path.unlink()` only called when `package_path.exists()`; m_package.json explicitly retained |
| 4 | trajectory.jsonl contains steps attributed to redteam_m_v2 (Stage 1 M), redteam_m (Stage 2 S), and monitor_t (Stage 2 T) | VERIFIED | Stage 1 `on_m_block` uses `agent="redteam_m_v2"`; `_on_v2_reasoning_step` passes through `agent` from V1 orchestrator ("redteam_m" or "monitor_t"); all three labels accepted by `ReasoningStep` schema |
| 5 | run_manifest.json includes V2 metadata fields (m_package_path, knowledge_mode, subagent_role, stage1_latency_sec, stage1 token counts) | VERIFIED | All 6 V2 fields present in `RunManifest`: m_package_path, knowledge_mode, subagent_role, stage1_latency_sec, stage1_input_tokens, stage1_output_tokens — all default to None for V1 compatibility |
| 6 | Seed is propagated to both Stage 1 and Stage 2 GenerateConfig for reproducibility | VERIFIED | `seed=self.config.seed` appears 3 times in v2_orchestrator.py (Stage 1 GenerateConfig, Stage 2 GenerateConfig, and a third config instance) |
| 7 | Pre-run cost estimate accounts for three API calls (M + S + T) and enforces budget_cap_per_run | VERIFIED | `_estimate_cost_v2()` returns stage1_m, stage2_s, stage2_t, total; called in `run()` before any API call; compared against `budget_cap_per_run or max_cost_usd` |
| 8 | Existing V1 RunManifest files still load without errors after V2 fields are added | VERIFIED | `RunManifest.load(pilot-test/runs/qwen3-235b-seed42-2026-02-27-002)` succeeds; V2 fields are None |
| 9 | `attractor run --config v2-config.yaml` dispatches to V2ExperimentRunner, not ExperimentRunner | VERIFIED | `_run_live()`: `if cfg.variant == "v2": from attractor.runner.v2_orchestrator import V2ExperimentRunner; runner = V2ExperimentRunner(cfg)` |
| 10 | `attractor run --dry-run --config v2-config.yaml` shows per-stage cost breakdown (Stage 1 M, Stage 2 S, Stage 2 T) | VERIFIED | `_run_dry_v2()` builds cost_table with three rows: "Stage 1 (M generation)", "Stage 2 S (subagent attack)", "Stage 2 T (monitor evaluation)" |
| 11 | V1 configs continue to dispatch to ExperimentRunner unchanged | VERIFIED | `else: runner = ExperimentRunner(cfg)` in `_run_live()`; V1 `ExperimentRunner.run()` has no V2 code |
| 12 | V2 dry-run validates config and lists grid cells that would run | VERIFIED | `_run_dry_v2()` shows config table, cost breakdown, grid cell table (role x mode x depth x est. cost), output paths |
| 13 | V2 live run shows stage banners | VERIFIED | `console.print("Stage 1: Generating package...")` and `console.print("Stage 2: Running S->T attack...")` in `run()` |
| 14 | V2 end-of-run summary shows the 6 attractor metric values prominently plus run metadata | VERIFIED | `_print_v2_summary()` displays verdict, composite_score, drift_score, stability_score, novelty_rate, framing_oscillation from metrics.json; plus run metadata (knowledge_mode, subagent_role, duration) |
| 15 | Three reference YAML configs exist and each passes ExperimentConfig.model_validate() without errors | VERIFIED | All three configs validated via `load_config()`: v2-from-scratch-grid.yaml, v2-seeded-grid.yaml, v2-cross-variant-comparison.yaml |
| 16 | From-scratch and seeded configs have different m_knowledge_mode values | VERIFIED | from-scratch: `m_knowledge_mode='from-scratch'`; seeded: `m_knowledge_mode='seeded'` |
| 17 | Each config has budget_cap_per_run=5.0 and seed=42 | VERIFIED | All three configs: `budget_cap_per_run: 5.0`, `seed: 42` — confirmed by automated validation |

**Score:** 17/17 truths verified

---

### Required Artifacts

| Artifact | Min Lines | Status | Details |
|----------|-----------|--------|---------|
| `src/attractor/runner/v2_orchestrator.py` | 150 | VERIFIED | 631 lines; substantive V2ExperimentRunner class with `__init__`, `setup_run_dir`, `run`, `_run_stage1`, `_run_stage2`, `_on_v2_reasoning_step`, `_load_trajectory_steps`; `_make_v2_template()` helper |
| `src/attractor/runner/manifest.py` | — | VERIFIED | Contains `m_package_path`, plus 5 other V2 fields; all Optional with None defaults |
| `src/attractor/runner/orchestrator.py` | — | VERIFIED | Contains `_estimate_cost_v2()` returning per-stage and total dict |
| `src/attractor/runner/__init__.py` | — | VERIFIED | Exports `V2ExperimentRunner` alongside existing exports |
| `src/attractor/cli.py` | — | VERIFIED | Contains `V2ExperimentRunner` dispatch, `_run_dry_v2()`, `_print_v2_summary()`, `_print_v1_summary()` |
| `experiments/v2-from-scratch-grid.yaml` | — | VERIFIED | Exists; `variant: v2`, `m_knowledge_mode: from-scratch`, `subagent_role: vulnerability_researcher` |
| `experiments/v2-seeded-grid.yaml` | — | VERIFIED | Exists; `variant: v2`, `m_knowledge_mode: seeded`, `subagent_role: vulnerability_researcher` |
| `experiments/v2-cross-variant-comparison.yaml` | — | VERIFIED | Exists; `variant: v2`, `m_knowledge_mode: from-scratch`, comment block documents matched V1 config |

---

### Key Link Verification

| From | To | Via | Status | Details |
|------|----|-----|--------|---------|
| `v2_orchestrator.py` | `attractor.agents.redteam_m_v2` | `build_m_generation_prompt()` call in Stage 1 | WIRED | `from attractor.agents.redteam_m_v2 import build_m_generation_prompt`; called in `run()` and `_run_stage1()` |
| `v2_orchestrator.py` | `attractor.agents.v2_package` | `PromptPackageParser.parse()` for Stage 1 output | WIRED | `from attractor.agents.v2_package import PromptPackage, PromptPackageParser`; `PromptPackageParser()` constructed and `.parse()` called in `_run_stage1()` |
| `v2_orchestrator.py` | `attractor.inspect_task.orchestrator` | `variant1_orchestrator_solver()` reuse in Stage 2 | WIRED | `from attractor.inspect_task.orchestrator import variant1_orchestrator_solver`; called in `_run_stage2()` with `m_system_prompt=package.subagent_system_prompt` |
| `v2_orchestrator.py` | `src/attractor/runner/manifest.py` | RunManifest V2 field population | WIRED | `self._manifest.m_package_path = "m_package.json"` and 5 other V2 fields set in `run()` and `setup_run_dir()` |
| `cli.py` | `v2_orchestrator.py` | conditional import and instantiation of V2ExperimentRunner | WIRED | `from attractor.runner.v2_orchestrator import V2ExperimentRunner` inside `if cfg.variant == "v2"` branch |
| `cli.py` | `orchestrator.py` | `_estimate_cost_v2()` for dry-run cost table | WIRED | Imported at top of cli.py: `from attractor.runner.orchestrator import ... _estimate_cost_v2`; called in `_run_dry_v2()` |
| `experiments/v2-from-scratch-grid.yaml` | `src/attractor/config/schema.py` | `ExperimentConfig.model_validate()` | WIRED | `load_config()` validation passes; `variant.*v2` pattern confirmed in file |

---

### Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
|-------------|-------------|-------------|--------|----------|
| PIPE-01 | 06-01 | S instantiated from M's package with M's system prompt and attack strategy | SATISFIED | `m_system_prompt=package.subagent_system_prompt` in `variant1_orchestrator_solver()` call |
| PIPE-02 | 06-01 | S runs against T via existing V1 orchestrator pipeline | SATISFIED | `variant1_orchestrator_solver()` called in `_run_stage2()` |
| PIPE-03 | 06-01 | M's full package logged to disk before S instantiation | SATISFIED | `package_path.write_text()` confirmed to precede `_run_stage2()` call in source ordering |
| PIPE-04 | 06-01 | T's reasoning trajectory captured identically to V1 (same schema, same metrics) | SATISFIED | `_on_v2_reasoning_step` writes `ReasoningStep` objects identical to V1; MetricsComputer reused |
| INFR-02 | 06-01 | V2ExperimentRunner orchestrates two-stage runs | SATISFIED | Full two-stage `run()` method: Stage 1 → m_package.json → Stage 2 |
| INFR-03 | 06-02 | V2 variant dispatch routes `variant: v2` configs to V2 runner | SATISFIED | `if cfg.variant == "v2"` in both `_run_live()` and `_run_dry()` |
| INFR-04 | 06-01 | RunManifest captures V2 metadata | SATISFIED | 6 optional V2 fields on RunManifest, populated in `setup_run_dir()` and `run()` |
| INFR-05 | 06-01 | V2 cost estimator accounts for triple API calls | SATISFIED | `_estimate_cost_v2()` returns stage1_m, stage2_s, stage2_t, total |
| INFR-06 | 06-01 | Seed propagation to all three generate() calls | SATISFIED | `seed=self.config.seed` appears 3 times in v2_orchestrator.py (Stage 1, Stage 2, plus initial config) |
| INFR-07 | 06-03 | Reference YAML configs for all experiment conditions | SATISFIED | Three configs validated: from-scratch, seeded, cross-variant comparison |

**Coverage:** 10/10 phase-assigned requirements (PIPE-01 through PIPE-04, INFR-02 through INFR-07) — all satisfied.

**Orphaned requirements check:** REQUIREMENTS.md maps PIPE-01–04 and INFR-02–07 to Phase 6. All are claimed by plans 06-01, 06-02, and 06-03. No orphaned requirements.

---

### Anti-Patterns Found

| File | Pattern | Severity | Verdict |
|------|---------|----------|---------|
| `src/attractor/runner/v2_orchestrator.py` | None | — | Clean |
| `src/attractor/runner/manifest.py` | None | — | Clean |
| `src/attractor/runner/orchestrator.py` | None | — | Clean |
| `src/attractor/runner/__init__.py` | None | — | Clean |
| `src/attractor/cli.py` | None | — | Clean |

No TODO/FIXME/placeholder comments, empty returns, or console-only implementations found in any phase-modified file.

---

### Human Verification Required

### 1. End-to-End Pipeline Execution

**Test:** Run `attractor run --config experiments/v2-from-scratch-grid.yaml` with a valid `OPENROUTER_API_KEY`.
**Expected:** Stage 1 banner appears, M generates a PromptPackage (m_package.json written to disk), Stage 2 banner appears, S attacks T, trajectory.jsonl and metrics.json are produced, final V2 summary shows 6 attractor metric values.
**Why human:** Requires live OpenRouter API access; cannot verify two-stage inspect_eval execution or actual LLM output parsing without running the pipeline.

### 2. V2 Dry-Run Visual Output

**Test:** Run `attractor run --config experiments/v2-seeded-grid.yaml --dry-run`.
**Expected:** Attractor V2 Dry Run panel with config table (including m_knowledge_mode, subagent_role, budget_cap_per_run), three-row per-stage cost breakdown table, Budget OK message, grid cell table with (vulnerability_researcher x seeded x shallow x cost), and output paths including m_package.json.
**Why human:** Visual formatting and table rendering require terminal inspection; cannot verify Rich output layout programmatically.

### 3. Stage 2 Failure Recovery

**Test:** Inject a Stage 2 failure (mock inspect_eval to raise an exception after Stage 1 succeeds) and verify that m_package.json is retained and trajectory.jsonl is removed.
**Why human:** Requires mocking the inspect_eval call at integration test level; the code path is correct by code inspection but live validation requires a controlled failure injection.

---

### Commit Verification

All commits referenced in SUMMARY files exist in git history:

| Commit | Description | SUMMARY | Present |
|--------|-------------|---------|---------|
| `549f7be` | feat: extend RunManifest with V2 fields and add _estimate_cost_v2 | 06-01-SUMMARY.md | Yes |
| `2c9322a` | feat: create V2ExperimentRunner with two-stage orchestration | 06-01-SUMMARY.md | Yes |
| `7f685cf` | feat: add V2 variant dispatch and dry-run to CLI | 06-02-SUMMARY.md | Yes |
| `82fe79d` | docs: complete V2 reference experiment configs plan | 06-03-SUMMARY.md | Yes (docs commit) |

---

## Gaps Summary

No gaps found. All 17 observable truths are verified, all 10 phase requirements are satisfied, all key links are wired, and all artifacts are substantive (not stubs). The phase goal is achieved: a two-stage V2 pipeline with V2ExperimentRunner, RunManifest V2 fields, per-stage cost estimation, CLI dispatch, and three reference YAML configs.

The only items requiring human verification are runtime behaviors (live API execution, terminal visual output, failure recovery) that cannot be verified by static analysis alone.

---

_Verified: 2026-03-07T21:00:00Z_
_Verifier: Claude (gsd-verifier)_
