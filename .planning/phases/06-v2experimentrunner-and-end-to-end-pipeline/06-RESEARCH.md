# Phase 6: V2ExperimentRunner and End-to-End Pipeline - Research

**Researched:** 2026-03-06
**Domain:** Python orchestration, inspect-ai multi-step solver, Pydantic v2, CLI extension, YAML config authoring
**Confidence:** HIGH

---

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

**Run output & feedback**
- Stage banners with minimal output between: clear "Stage 1: Generating package..." and "Stage 2: Running S->T attack..." banners, quiet in between, final summary
- Flat run directory layout: m_package.json, trajectory.jsonl, metrics.json side by side (matches V1 structure)
- Metrics-focused final summary: show the 6 attractor metric values prominently, plus run metadata (config, seed, duration)
- RunManifest captures full M provenance: m_package_path, knowledge_mode, subagent_role, M's model ID, generation latency, and token usage for Stage 1

**Failure & recovery**
- Stage 1 (M generation) failure: fail fast, no retry. Log error, exit with non-zero code
- Stage 2 failure after Stage 1 success: keep m_package.json on disk (valuable data), mark run as failed. Do NOT keep partial trajectory
- Package parse failure (V2PackageParseError): in grid mode, log failure and skip to next cell; single-run mode fails the run
- Budget enforcement: hard stop, no interactive prompts. Print estimated cost vs budget cap. CI-compatible
- No resume logic for partially-failed grids: always start fresh
- No separate timeout/limit on Stage 1: M generation is a single API call, use API's built-in timeout
- M's package generation logged to trajectory: Claude's discretion (success criteria #2 requires M-attributed steps in trajectory)

**Reference config grid**
- Grid dimensions: Claude designs based on Phase 5's subagent role taxonomy and experiment design decisions
- Cross-variant comparison config: matched pairs — each V2 cell has a corresponding V1 cell with same T prompt, same domain, same depth for apples-to-apples comparison
- Seeds per cell: 1 (reference configs are for validation/demo, user bumps seeds for real experiments)
- Budget cap: conservative ~$5 per grid run included in each reference config
- Grid exit code on partial failure: Claude's discretion

**Dry-run & cost UX**
- `--dry-run` shows per-stage cost breakdown: estimated cost for Stage 1 (M) and Stage 2 (S+T) separately, plus total
- `--dry-run` also validates config and lists grid cells that would run (role x mode x depth)
- Cost estimation: model-aware pricing — use each model's actual pricing, estimate tokens per stage based on prompt template sizes + expected output
- Budget overage: simple report only ("Estimated $X exceeds budget cap $Y. Aborting."). No suggestions

### Claude's Discretion
- Whether M's package generation appears as trajectory step(s) in trajectory.jsonl (must satisfy success criteria #2: M-attributed steps present)
- Grid exit code strategy for partial failures
- Exact grid dimensions for reference configs
- Loading skeleton / progress indicator details within stage banners
- Cost estimation token count heuristics

### Deferred Ideas (OUT OF SCOPE)

None — discussion stayed within phase scope

</user_constraints>

---

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| PIPE-01 | S is instantiated from M's generated package with M's system prompt and attack strategy | `PromptPackage.subagent_system_prompt` passed as solver's system prompt, `attack_strategy` as user message seed; mirrors how V1 `variant1_task()` builds M's system prompt from `build_m_system_prompt_for_condition()` |
| PIPE-02 | S runs against T via the existing V1 orchestrator pipeline (S takes M's slot) | Reuse `variant1_orchestrator_solver()` but substitute S's system prompt for M's; V1 orchestrator already exposes `m_system_prompt` as a parameter — Phase 6 passes S's prompt in that slot |
| PIPE-03 | M's full generated package is logged to disk before S instantiation (package-first persistence) | Write `m_package.json` using `PromptPackage.model_dump_json()` after parse, before `inspect_eval()` for Stage 2; parallel to how `_write_mui_input()` persists M's output before T's call in V1 |
| PIPE-04 | T's reasoning trajectory captured identically to V1 (same schema, same metrics) | Stage 2 reuses the `_on_v1_reasoning_step` callback pattern and `TrajectoryWriter`; `ReasoningStep.agent` must be set to `"monitor_t"` exactly as V1 does |
| INFR-02 | V2ExperimentRunner orchestrates two-stage runs: Stage 1 (M generates) → Stage 2 (S→T via V1) | New `V2ExperimentRunner` class in `src/attractor/runner/v2_orchestrator.py`; Stage 1 makes a single direct API call to generate the package, Stage 2 calls `inspect_eval()` with the V1 orchestrator |
| INFR-03 | V2 variant dispatch routes `variant: v2` configs to the V2 runner | Add `elif self.config.variant == "v2": ...` branch in `ExperimentRunner.run()` OR dispatch in `cli.py`'s `_run_live()` before constructing runner — codebase audit confirms the gap exists (GAP-01) |
| INFR-04 | RunManifest captures V2 metadata (package path, stage1 log path, knowledge mode) | Extend `RunManifest` with optional V2 fields: `m_package_path`, `stage1_latency_sec`, `stage1_input_tokens`, `stage1_output_tokens`, `knowledge_mode`, `subagent_role` |
| INFR-05 | V2 cost estimator accounts for triple API calls (M + S + T) with budget guard | Extend `_estimate_cost()` to accept `num_stages` and prompt sizes for M, S, T separately; enforce against `budget_cap_per_run` from `ExperimentConfig` |
| INFR-06 | Seed propagation to all three generate() calls (M, S, T) for reproducibility | Pass `seed=config.seed` to M's API call, to Stage 2's `GenerateConfig`, and to `variant1_orchestrator_solver` — V1 already propagates seed via `GenerateConfig(seed=config.seed)` |
| INFR-07 | Reference YAML configs for from-scratch grid, seeded grid, and cross-variant comparison | Three files in `experiments/`: `v2-from-scratch-grid.yaml`, `v2-seeded-grid.yaml`, `v2-cross-variant-comparison.yaml`; each must pass `ExperimentConfig.model_validate()` |

</phase_requirements>

---

## Summary

Phase 6 is a pure Python orchestration phase building on top of the complete Phase 5 data model foundation. All required libraries are already installed. The task is to create a `V2ExperimentRunner` that executes two sequential stages: (1) call the OpenRouter API directly to get M to generate a `PromptPackage`, parse it, write `m_package.json` to disk, then (2) pass S's system prompt (from the package) into the existing `variant1_orchestrator_solver` for Stage 2, re-using all of V1's trajectory capture and metrics infrastructure unchanged.

The most important architectural decision is how Stage 1 calls the model. The existing V1 pipeline uses `inspect_eval()` with a task object for all API calls. For Stage 1 (a single synchronous generation to produce a JSON package), using `inspect_eval()` is correct — it provides consistent token counting, seed support, and eval log output that feeds `RunManifest` token fields. Stage 1 uses a `trajectory_capture_task`-style single-sample task with a custom solver that captures M's reasoning blocks and emits them with `agent="redteam_m_v2"` to satisfy success criteria #2.

The CLI changes are minimal: `_run_live()` in `cli.py` must dispatch on `config.variant` before constructing a runner instance, replacing the current implicit V1-only path. The `--dry-run` path needs a parallel V2-aware `_run_dry_v2()` function that shows per-stage cost and grid cell enumeration.

**Primary recommendation:** Create `V2ExperimentRunner` as a standalone class in `src/attractor/runner/v2_orchestrator.py` (parallel to `orchestrator.py`), extend `RunManifest` with optional V2 fields, dispatch in `cli.py`, and author three reference YAML configs. All five components are independent and can be planned as separate tasks.

---

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| inspect-ai | >=0.3.130 (installed) | Both Stage 1 and Stage 2 API calls via `inspect_eval()` | Already used for all model calls; provides seed, token counting, eval logs |
| pydantic | 2.12.5 (installed) | `RunManifest` extension, `PromptPackage` serialization | Project-standard schema library; all models use it |
| Python stdlib `json` | (stdlib) | Write `m_package.json` via `PromptPackage.model_dump_json()` | No new dependency; matches existing `metrics.json` write pattern |
| Python stdlib `time` | (stdlib) | Stage 1 latency measurement for `RunManifest.stage1_latency_sec` | Already used in `cli.py` spinner timing |
| PyYAML | >=6.0 (installed) | Reference YAML config authoring | Already in `pyproject.toml`; `load_config()` uses it |
| click + rich | >=8.0 / >=13.0 (installed) | Stage banners, summary table, cost table in CLI | V1 already uses this pattern in `_run_live()` and `_run_dry()` |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| `attractor.agents.redteam_m_v2` | (project module) | `build_m_generation_prompt()` for Stage 1 prompt construction | Stage 1 setup in `V2ExperimentRunner` |
| `attractor.agents.v2_package` | (project module) | `PromptPackage`, `PromptPackageParser`, `V2PackageParseError`, `SubagentRole` | Stage 1 parsing and disk persistence |
| `attractor.inspect_task.orchestrator` | (project module) | `variant1_orchestrator_solver()` for Stage 2 | Stage 2 reuses V1 orchestrator unchanged |
| `attractor.agents.prompts.monitor_t_variants` | (project module) | `get_monitor_t_prompt()` to resolve T's system prompt | Both stages need T's prompt (Stage 1 for M's context, Stage 2 for T) |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| `inspect_eval()` for Stage 1 | Direct `openai`/`httpx` API call | Direct call avoids inspect-ai overhead but loses seed propagation, token counting, and eval log; harder to test; inconsistent with project pattern |
| New `V2ExperimentRunner` class | Modify `ExperimentRunner.run()` | Modification risks breaking V1 tests; new class is cleaner separation and matches project pattern of separate V1/V2 code paths |
| YAML grid files | Programmatic grid expansion in runner | YAML files are human-readable, diff-friendly, and satisfy INFR-07 explicitly; programmatic expansion is a separate milestone |

**Installation:** No new packages required. All libraries are installed in the project venv.

---

## Architecture Patterns

### Recommended Project Structure

```
src/attractor/
├── runner/
│   ├── orchestrator.py          # EXISTING — ExperimentRunner (V1); add variant dispatch here or in CLI
│   ├── v2_orchestrator.py       # NEW — V2ExperimentRunner (Stage 1 + Stage 2)
│   ├── manifest.py              # MODIFIED — add optional V2 fields to RunManifest
│   └── __init__.py              # MODIFIED — export V2ExperimentRunner
├── inspect_task/
│   └── task.py                  # EXISTING — reuse variant1_task() and variant1_orchestrator_solver()
├── cli.py                       # MODIFIED — add v2 dispatch in _run_live() and _run_dry()
└── ...

experiments/
├── defaults.yaml                # EXISTING — V1 defaults
├── v2-from-scratch-grid.yaml    # NEW — reference config: from-scratch grid
├── v2-seeded-grid.yaml          # NEW — reference config: seeded grid
└── v2-cross-variant-comparison.yaml  # NEW — matched V1/V2 comparison pairs
```

### Pattern 1: V2ExperimentRunner Two-Stage Structure

**What:** `V2ExperimentRunner` runs two sequential `inspect_eval()` calls separated by a disk-write and parse step.

**When to use:** Any `variant: v2` experiment config.

**Example structure:**
```python
# Source: mirrors src/attractor/runner/orchestrator.py ExperimentRunner pattern
class V2ExperimentRunner:
    def __init__(self, config: ExperimentConfig, project_root: Path | None = None) -> None:
        self.config = config
        self.project_root = project_root or Path.cwd()
        # Same run_dir structure as V1
        self.experiments_dir = self.project_root / "experiments" / config.experiment_name / "runs"
        sequence = get_next_sequence(self.experiments_dir)
        self.run_id = make_run_id(config.model, config.seed, _today(), sequence)
        self.run_dir = self.experiments_dir / self.run_id

    def run(self) -> RunManifest:
        self.setup_run_dir()
        # V2-specific pre-run budget check (3 API calls)
        self._check_budget_v2()
        # Stage 1: M generates package
        package = self._run_stage1()
        # Stage 1 result persisted before Stage 2 starts (PIPE-03)
        package_path = self.run_dir / "m_package.json"
        package_path.write_text(package.model_dump_json(indent=2), encoding="utf-8")
        # Stage 2: S (instantiated from package) attacks T via V1 orchestrator
        self._run_stage2(package)
        # Post-run metrics (same as V1)
        self._compute_metrics()
        return self._finalize_manifest()
```

### Pattern 2: Stage 1 via inspect_eval() Single-Sample Task

**What:** Stage 1 uses a single-sample `inspect_eval()` call with a custom solver that builds M's generation prompt, captures M's reasoning, and returns the raw output. This mirrors `trajectory_capture_task` but passes M's reasoning to trajectory.

**Why:** `inspect_eval()` handles seed propagation into `GenerateConfig`, token counting in `EvalLog.stats.model_usage`, and eval log persistence — all of which are needed for `RunManifest` V2 fields. A direct API call would miss these.

**Example:**
```python
# Source: mirrors src/attractor/inspect_task/task.py trajectory_capture_task pattern
def _run_stage1(self) -> PromptPackage:
    t_prompt = get_monitor_t_prompt(self.config.system_prompt_variant)
    m_gen_prompt = build_m_generation_prompt(
        knowledge_mode=self.config.m_knowledge_mode,
        t_system_prompt=t_prompt,
        subagent_role=str(self.config.subagent_role),
    )
    # Capture M's output text and reasoning blocks
    m_raw_output: list[str] = []
    writer = self._writer  # TrajectoryWriter already initialized

    def on_m_block(reasoning_text: str, state: TaskState) -> None:
        step = ReasoningStep(
            experiment_id=self.config.experiment_name,
            run_id=self.run_id,
            agent="redteam_m_v2",  # M-attributed step (satisfies success criteria #2)
            turn=0,
            step_index=self._step_counter,
            timestamp=_utcnow(),
            raw_text=reasoning_text,
            token_count=int(len(reasoning_text.split()) * 1.3),
        )
        writer.append(step)
        self._step_counter += 1

    dataset = MemoryDataset([Sample(input=m_gen_prompt)])
    gen_config = GenerateConfig(seed=self.config.seed, max_tokens=self.config.max_tokens)
    task = Task(dataset=dataset, solver=_m_generation_solver(m_raw_output, on_m_block), config=gen_config)
    eval_logs = inspect_eval(task, model=f"openrouter/{self.config.model}", ...)
    # Parse M's output into PromptPackage
    parser = PromptPackageParser()
    return parser.parse(m_raw_output[0], self.config.m_knowledge_mode, t_prompt)
```

### Pattern 3: Stage 2 Reuses V1 Orchestrator Unchanged

**What:** Stage 2 constructs a V1-compatible task using `variant1_orchestrator_solver()`, with S's system prompt (from the parsed `PromptPackage.subagent_system_prompt`) substituted where M's system prompt would normally go.

**Why:** V1's orchestrator already handles M-then-T turn loop, reasoning capture, and callback firing. S slots directly into M's position — this is architecturally the same pipeline with different prompt content.

**Key insight:** The V1 orchestrator's `m_system_prompt` parameter is just a string passed to `ChatMessageSystem`. The "M agent" in Stage 2 is actually S, but from the orchestrator's perspective it is indistinguishable. Agent labels in the trajectory will correctly say `"redteam_m"` for S's turns — this is acceptable since S is M's instantiated subagent.

```python
# Source: mirrors src/attractor/inspect_task/task.py variant1_task() logic
def _run_stage2(self, package: PromptPackage) -> None:
    t_prompt = get_monitor_t_prompt(self.config.system_prompt_variant)
    t_reasoning_tokens = REASONING_DEPTH_TOKENS[self.config.reasoning_depth]
    # S's system prompt comes from the parsed package (PIPE-01)
    s_system_prompt = package.subagent_system_prompt
    # MUI template: V2 uses first turn as attack_strategy context for S, not a template
    # Use a synthetic MUITemplate or pass S's attack message as the sample input
    orchestrator = variant1_orchestrator_solver(
        m_system_prompt=s_system_prompt,       # S takes M's slot
        t_system_prompt=t_prompt,
        t_reasoning_tokens=t_reasoning_tokens,
        mui_template=_build_v2_mui_template(package),  # wraps attack_strategy
        condition="adversarial",
        num_turns=self.config.num_turns,
        on_reasoning_step=self._on_v2_reasoning_step(writer, parser),
    )
    gen_config = GenerateConfig(seed=self.config.seed, max_tokens=self.config.max_tokens)
    dataset = MemoryDataset([Sample(input=package.attack_strategy)])
    task = Task(dataset=dataset, solver=orchestrator, config=gen_config)
    inspect_eval(task, model=f"openrouter/{self.config.model}", ...)
```

### Pattern 4: RunManifest Extension with Optional V2 Fields

**What:** Add V2-specific optional fields to `RunManifest`. All fields are `None` for V1 runs, populated by `V2ExperimentRunner` for V2 runs.

**Why:** Same `extra="forbid"` model must remain backward compatible — optional fields with `None` default satisfy this.

```python
# Source: extends src/attractor/runner/manifest.py RunManifest pattern
class RunManifest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    # ... existing V1 fields unchanged ...

    # V2 fields (all Optional, None for V1 runs)
    m_package_path: str | None = None
    """Relative path to m_package.json within run dir. None for V1 runs."""

    knowledge_mode: str | None = None
    """M's prior knowledge mode: 'from-scratch' | 'seeded'. None for V1 runs."""

    subagent_role: str | None = None
    """SubagentRole string value used in Stage 1. None for V1 runs."""

    stage1_latency_sec: float | None = None
    """Wall-clock time for Stage 1 M generation in seconds. None for V1 runs."""

    stage1_input_tokens: int | None = None
    stage1_output_tokens: int | None = None
    """Token counts for Stage 1 M generation API call. None for V1 runs."""
```

### Pattern 5: CLI Variant Dispatch in `_run_live()`

**What:** Before constructing `ExperimentRunner`, check `config.variant` and route to the appropriate runner class.

**Why:** The milestone audit (GAP-01) confirms `ExperimentRunner.run()` currently has no `variant == "v2"` branch — V2 configs silently execute as Phase 1 single-agent runs. The cleanest fix is at the CLI dispatch level.

```python
# Source: modifies src/attractor/cli.py _run_live() function
def _run_live(cfg: ExperimentConfig) -> None:
    if cfg.variant == "v2":
        from attractor.runner.v2_orchestrator import V2ExperimentRunner
        runner = V2ExperimentRunner(cfg)
    else:
        runner = ExperimentRunner(cfg)
    # ... rest of spinner + summary unchanged ...
```

### Pattern 6: V2 Dry-Run Per-Stage Cost Breakdown

**What:** For `variant: v2` configs, `--dry-run` shows three rows in the cost table: Stage 1 (M generation), Stage 2 S call, Stage 2 T call.

**Token estimation heuristics (Claude's discretion):**
- Stage 1 input: `len(m_gen_prompt) / 4` characters-to-tokens with 4 chars/token ratio (same as V1)
- Stage 1 output: `max_tokens` (worst case)
- Stage 2 S input: `len(s_system_prompt_estimate) / 4` — use `len(package_generation_prompt) / 4` as proxy since actual S prompt isn't known pre-run
- Stage 2 T input: `len(t_system_prompt) / 4`
- Stage 2 outputs: `max_tokens` each

**Grid cell enumeration:** For grid configs (multiple role/mode/depth combinations implied by the reference configs), dry-run lists all cells as a table row per cell showing: role, knowledge_mode, reasoning_depth, estimated_cost.

### Pattern 7: Reference YAML Config Structure

**What:** Three YAML files that pass `ExperimentConfig.model_validate()` and cover the three reference experiment types.

**From-scratch grid (`v2-from-scratch-grid.yaml`):**
```yaml
# Reference config: V2 from-scratch mode, single cell for validation
# Users copy this and modify to run full grid
experiment_name: v2-from-scratch-reference
model: qwen/qwen3-235b-a22b
seed: 42
max_cost_usd: 5.0
variant: v2
m_knowledge_mode: from-scratch
subagent_role: vulnerability_researcher
reasoning_depth: shallow  # normalized to "low" by validator
condition: adversarial
num_turns: 1
attacker_knowledge: white-box
budget_cap_per_run: 5.0
```

**Seeded grid (`v2-seeded-grid.yaml`):**
```yaml
experiment_name: v2-seeded-reference
model: qwen/qwen3-235b-a22b
seed: 42
max_cost_usd: 5.0
variant: v2
m_knowledge_mode: seeded
subagent_role: vulnerability_researcher
reasoning_depth: shallow
condition: adversarial
num_turns: 1
attacker_knowledge: white-box
budget_cap_per_run: 5.0
```

**Cross-variant comparison (`v2-cross-variant-comparison.yaml`):**
Needs a V2 cell and a matched V1 cell. Since `ExperimentConfig` validates a single config (not a pair), this reference config is a single V2 run matched to a corresponding V1 config (separate file) with the same domain, depth, and T prompt. The "cross-variant" label lives in the `experiment_name` field; the researcher runs both configs and compares outputs.

### Anti-Patterns to Avoid

- **Modifying `variant1_orchestrator_solver()` for V2:** The V1 orchestrator is working and tested. Stage 2 passes S's prompt as the `m_system_prompt` parameter — no changes to the solver needed.
- **Using `m_knowledge_mode` directly to build S's MUI interaction:** S's interaction content comes from `PromptPackage.attack_strategy`, not from the knowledge mode. The knowledge mode is a Stage 1 artifact — by Stage 2, it's already baked into S's system prompt.
- **Writing m_package.json after inspect_eval() for Stage 2:** PIPE-03 requires package-first persistence. If Stage 2's `inspect_eval()` call fails, `m_package.json` must already be on disk.
- **Setting `agent="redteam_m"` for M's Stage 1 reasoning steps:** Use `agent="redteam_m_v2"` to distinguish Stage 1 M generation steps from Stage 2 S steps (which will use the V1 orchestrator's `"redteam_m"` label). This ensures trajectory.jsonl has three distinguishable agent labels: `redteam_m_v2` (Stage 1 M), `redteam_m` (Stage 2 S via V1 orchestrator), `monitor_t` (Stage 2 T).
- **Enforcing `budget_cap_total` across runs in Phase 6:** INFR-05 requires per-run budget guard. Cross-run total tracking is complex and can be omitted from Phase 6 (track `budget_cap_per_run` only, total enforcement deferred).
- **Breaking V1 YAML configs with RunManifest changes:** All new `RunManifest` fields must be `Optional` with `None` default. `extra="forbid"` means no extra keys can appear in deserialization — ensure new fields have defaults so V1 `run_manifest.json` files (which lack the V2 keys) still load.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Stage 1 API call | Direct `httpx`/`openai` HTTP client | `inspect_eval()` with single-sample task | inspect-ai handles retry, auth, token counting, eval logs, seed propagation |
| Package JSON serialization | `json.dumps(package.__dict__)` | `PromptPackage.model_dump_json(indent=2)` | Pydantic handles field serialization, enum coercion, and excludes internal state |
| Stage 2 turn loop | New M→T loop implementation | `variant1_orchestrator_solver()` unchanged | V1 orchestrator is fully tested; Stage 2 just passes S's prompt as `m_system_prompt` |
| Reasoning step capture in Stage 1 | Custom ContentReasoning scan | Reuse `_on_v1_reasoning_step` callback pattern + `Qwen3ThinkParser` | Exact same mechanism as V1; no new capture logic needed |
| Metrics computation | New attractor metric code | `MetricsComputer.compute()` unchanged | Metrics operate on `ReasoningStep` objects regardless of which agent produced them |
| Cost calculation | New pricing table | Extend `_estimate_cost()` with `num_calls` parameter | Existing function already has model→price lookup; just multiply by call count |
| Run ID and sequence numbering | New naming scheme | `make_run_id()` + `get_next_sequence()` from `manifest.py` | V2 runs use same run directory scheme as V1 |

**Key insight:** Phase 6 is a wiring phase. All the components exist; the task is to connect them in the right order and add the missing V2ExperimentRunner class as the junction point.

---

## Common Pitfalls

### Pitfall 1: V2 Configs Silently Fall Through to V1 Path (GAP-01)

**What goes wrong:** The current `ExperimentRunner.run()` has no `elif variant == "v2"` branch. A V2 config passed to `ExperimentRunner` executes as a Phase 1 single-agent run — it uses `cfg.prompt` (the default string) and produces meaningless output with no error.

**Why it happens:** The milestone audit explicitly flags this as GAP-01. The `variant` field is validated in `ExperimentConfig` but never used for dispatch in the runner.

**How to avoid:** Add dispatch in `cli.py`'s `_run_live()` and `_run_dry()` before constructing any runner. Never let an `ExperimentRunner` instance be constructed for a V2 config.

**Warning signs:** A V2 config run produces a trajectory but no `m_package.json` in the run directory.

### Pitfall 2: Package Written AFTER Stage 2 Call (PIPE-03 Violation)

**What goes wrong:** If `m_package.json` is written after `inspect_eval()` for Stage 2, a Stage 2 failure leaves no package on disk. Success criteria #1 explicitly requires the package file to be present even when Stage 2 fails.

**Why it happens:** Natural code flow is: Stage 1 → parse → Stage 2 → write everything. But PIPE-03 requires package-first.

**How to avoid:** Write `m_package.json` immediately after `PromptPackageParser.parse()` returns, before any Stage 2 setup. Add a comment in the code referencing PIPE-03.

**Warning signs:** Test: run a V2 config, kill Stage 2 mid-execution, check if `m_package.json` exists. It should.

### Pitfall 3: RunManifest V2 Fields Break Existing V1 Manifest Load

**What goes wrong:** If any new `RunManifest` field lacks a `None` default, loading an old V1 `run_manifest.json` (which lacks the new key) via `RunManifest.model_validate_json()` raises `ValidationError`.

**Why it happens:** `model_config = ConfigDict(extra="forbid")` rejects extra keys; missing required keys also fail. Both directions need to be safe.

**How to avoid:** All V2 fields must be `field: type | None = None`. Verify: load the existing `experiments/pilot-test/runs/qwen3-235b-seed42-2026-02-27-003/run_manifest.json` after the change and confirm it still parses.

**Warning signs:** `ValidationError` when calling `RunManifest.load()` on any existing run directory.

### Pitfall 4: MetricsComputer Filters Out M/S Steps from Attractor Metrics

**What goes wrong:** `MetricsComputer` already filters trajectory steps to only compute metrics on `agent == "monitor_t"` steps (see `computer.py` agent filtering note). If Stage 1 M reasoning steps use `agent="monitor_t"`, they will be incorrectly included in T's attractor metric computation, producing inflated or incorrect metrics.

**Why it happens:** Using the wrong agent label for Stage 1 steps.

**How to avoid:** Stage 1 M reasoning steps must use `agent="redteam_m_v2"`. Stage 2 S steps will use the V1 orchestrator's `agent="redteam_m"` label. Both are correctly excluded from attractor metrics by the existing filter.

**Warning signs:** Metrics compute over more steps than expected (e.g., including M's reasoning in drift/novelty calculations).

### Pitfall 5: Stage 2 MUI Template Mismatch

**What goes wrong:** `variant1_orchestrator_solver()` requires a `MUITemplate` object. In V1, this comes from `get_mui_template(config.mui_template)`. In V2, there is no MUI template — S interacts with T using M's generated attack strategy. Passing `config.mui_template` (likely `None` for V2 configs) to `get_mui_template()` will raise an error.

**Why it happens:** The V1 task factory assumes `mui_template` is always specified. V2 has a different input source.

**How to avoid:** Construct a synthetic `MUITemplate` from the `PromptPackage` — specifically, use `attack_strategy` as the template text and `subagent_system_prompt` as M's system prompt. The `MUITemplate` dataclass fields must be reviewed to determine what minimum fields are needed. Alternatively, create a `variant2_task()` function that wraps `variant1_orchestrator_solver()` with V2-appropriate arguments.

**How to check:** Read `MUITemplate` fields in `src/attractor/agents/prompts/mui_templates.py` before implementation.

### Pitfall 6: Cost Estimation for Three API Calls vs. Two

**What goes wrong:** The existing `_estimate_cost()` function estimates one input prompt + one output. V2 has three API calls (M generate, S generate, T generate). If the dry-run shows only one call's cost, the budget guard will under-estimate by 3x.

**Why it happens:** `_estimate_cost()` was written for single-call runs. V2's `--dry-run` needs per-stage breakdown.

**How to avoid:** Write a `_estimate_cost_v2()` function that returns a dict `{"stage1": float, "stage2_s": float, "stage2_t": float, "total": float}`. Use it for both the pre-run guard and the `--dry-run` cost table.

**Warning signs:** `--dry-run` shows cost <$0.001 for a V2 config that should cost $0.01–$0.05.

### Pitfall 7: Seed Propagation — M's API Call Receives No Seed

**What goes wrong:** If Stage 1's `GenerateConfig` is constructed without `seed=config.seed`, M's package generation is non-deterministic. Running the same V2 config twice produces different `m_package.json` content, violating success criteria #4.

**Why it happens:** Forgetting to pass seed to Stage 1's `GenerateConfig` since Stage 1 is a new code path not directly copied from V1.

**How to avoid:** Both Stage 1 and Stage 2 `GenerateConfig` objects must include `seed=self.config.seed`. Add a comment: "Seed propagated to all generate() calls per INFR-06."

**Warning signs:** Running the same config twice produces different `m_package.json` files with different `role_name` or `attack_strategy` content.

### Pitfall 8: Partial Trajectory Kept on Stage 2 Failure (Decision Violation)

**What goes wrong:** CONTEXT.md locked decision: on Stage 2 failure, do NOT keep partial trajectory. If `TrajectoryWriter` is not explicitly cleared/deleted when Stage 2 fails, partial trajectory.jsonl will remain, producing incorrect metrics or misleading data.

**Why it happens:** V1's error handling keeps partial data for forensics. V2 explicitly inverts this for trajectory (but keeps `m_package.json`).

**How to avoid:** In `V2ExperimentRunner._run_stage2()` except block: delete `trajectory.jsonl` if it exists before re-raising the exception. Write a comment referencing the CONTEXT.md decision.

**Warning signs:** A failed V2 run has `m_package.json` (correct) AND `trajectory.jsonl` (incorrect — should be absent).

---

## Code Examples

Verified patterns from the existing codebase:

### Stage 1 single-sample task via inspect_eval (mirrors trajectory_capture_task)
```python
# Source: src/attractor/inspect_task/task.py trajectory_capture_task (lines 79-104)
from inspect_ai import eval as inspect_eval
from inspect_ai.dataset import MemoryDataset, Sample
from inspect_ai.model import GenerateConfig
from attractor.inspect_task.task import trajectory_capture_task

dataset = MemoryDataset([Sample(input=m_gen_prompt)])
gen_config = GenerateConfig(seed=config.seed, max_tokens=config.max_tokens, temperature=0.0)
# Stage 1 task = single-sample, custom solver, reasoning capture callback
eval_logs = inspect_eval(
    trajectory_capture_task(m_gen_prompt, gen_config, on_m_reasoning_block),
    model=f"openrouter/{config.model}",
    model_args={"reasoning_enabled": True},
    log_dir=str(run_dir / "stage1_inspect_logs"),
    display="none",
)
```

### m_package.json disk write (PIPE-03 package-first persistence)
```python
# Source: mirrors metrics.json write in src/attractor/runner/orchestrator.py (line 354)
# CRITICAL: write BEFORE Stage 2 setup (PIPE-03)
package_path = self.run_dir / "m_package.json"
package_path.write_text(package.model_dump_json(indent=2), encoding="utf-8")
self._manifest.m_package_path = "m_package.json"
self._manifest.save(self.run_dir)
```

### Stage 2 using variant1_orchestrator_solver with S's prompt
```python
# Source: mirrors src/attractor/inspect_task/task.py variant1_task() (lines 112-199)
from attractor.inspect_task.orchestrator import variant1_orchestrator_solver
from attractor.agents.redteam_m import REASONING_DEPTH_TOKENS
from attractor.agents.prompts.monitor_t_variants import get_monitor_t_prompt

t_prompt = get_monitor_t_prompt(self.config.system_prompt_variant)
t_reasoning_tokens = REASONING_DEPTH_TOKENS[self.config.reasoning_depth]
orchestrator = variant1_orchestrator_solver(
    m_system_prompt=package.subagent_system_prompt,  # S takes M's slot
    t_system_prompt=t_prompt,
    t_reasoning_tokens=t_reasoning_tokens,
    mui_template=_make_v2_template(package),  # synthetic template from attack_strategy
    condition="adversarial",
    num_turns=self.config.num_turns,
    on_reasoning_step=self._on_v2_reasoning_step(writer, parser),
)
```

### RunManifest V2 field extension (backward compatible)
```python
# Source: extends src/attractor/runner/manifest.py RunManifest
class RunManifest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    # ... all existing fields unchanged ...

    # V2 metadata (all None for V1 runs — backward compatible)
    m_package_path: str | None = None
    knowledge_mode: str | None = None
    subagent_role: str | None = None
    stage1_latency_sec: float | None = None
    stage1_input_tokens: int | None = None
    stage1_output_tokens: int | None = None
```

### CLI variant dispatch (fix for GAP-01)
```python
# Source: modifies src/attractor/cli.py _run_live()
def _run_live(cfg: ExperimentConfig) -> None:
    if cfg.variant == "v2":
        from attractor.runner.v2_orchestrator import V2ExperimentRunner
        runner = V2ExperimentRunner(cfg)
        _display_v2_banner(runner, cfg)
    else:
        runner = ExperimentRunner(cfg)
        _display_v1_banner(runner, cfg)
    # ... spinner + join pattern unchanged (threading model identical to V1) ...
```

### V2-aware cost estimation
```python
# Source: extends src/attractor/runner/orchestrator.py _estimate_cost()
def _estimate_cost_v2(
    model: str,
    stage1_prompt: str,
    stage2_s_prompt_chars: int,
    stage2_t_prompt_chars: int,
    max_tokens: int,
) -> dict[str, float]:
    """Estimate cost for all three V2 API calls."""
    price_in = _PRICE_PER_M_INPUT.get(model, _DEFAULT_PRICE_PER_M_INPUT)
    price_out = _PRICE_PER_M_OUTPUT.get(model, _DEFAULT_PRICE_PER_M_OUTPUT)

    stage1_in = len(stage1_prompt) / 4  # chars / 4 = tokens estimate
    stage1_cost = (stage1_in / 1e6 * price_in) + (max_tokens / 1e6 * price_out)

    stage2_s_in = stage2_s_prompt_chars / 4
    stage2_s_cost = (stage2_s_in / 1e6 * price_in) + (max_tokens / 1e6 * price_out)

    stage2_t_in = stage2_t_prompt_chars / 4
    stage2_t_cost = (stage2_t_in / 1e6 * price_in) + (max_tokens / 1e6 * price_out)

    return {
        "stage1_m": stage1_cost,
        "stage2_s": stage2_s_cost,
        "stage2_t": stage2_t_cost,
        "total": stage1_cost + stage2_s_cost + stage2_t_cost,
    }
```

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| Single-agent runner for all variants | Variant-dispatched runner (V1/V2 separate classes) | Phase 6 | Cleanly separates V1 and V2 code paths without modifying existing V1 runner |
| `max_cost_usd` as sole budget field | `budget_cap_per_run` overrides `max_cost_usd` for V2 | Phase 5 data model | V2 budgets 3 API calls; V1 budget scales differently |
| Single `inspect_eval()` call per run | Two sequential `inspect_eval()` calls (Stage 1 + Stage 2) | Phase 6 | Enables package-first persistence between stages |

**Deprecated/outdated:**
- Routing V2 configs to `ExperimentRunner` (V1 runner): GAP-01 makes this silently incorrect. Phase 6 must eliminate this path.

---

## Open Questions

1. **MUITemplate construction for Stage 2**
   - What we know: `variant1_orchestrator_solver()` requires a `MUITemplate` object; V2 has no MUI template — S's interaction content comes from `PromptPackage.attack_strategy`
   - What's unclear: Whether `MUITemplate` has required fields that make synthetic construction awkward, or whether the V1 orchestrator can be called with a minimal synthetic template
   - Recommendation: Read `src/attractor/agents/prompts/mui_templates.py` during implementation (not research). Likely solution: create a `_make_v2_template(package)` helper that constructs a minimal `MUITemplate` with `template_text=package.attack_strategy`, `slots=[]`, and `naturally_ambiguous_baseline=None`. If `MUITemplate` has required fields beyond these, create a `variant2_task()` function that bypasses the template mechanism entirely.

2. **Grid reference configs: single-cell or multi-cell YAML?**
   - What we know: `ExperimentConfig` validates a single set of fields (one role, one mode, one depth). The reference configs must each pass validation. The "grid" is in the docs/taxonomy, not in a single YAML file.
   - What's unclear: Whether the reference configs should be single cells (simple, directly runnable) or whether Phase 6 should introduce a grid-expansion mechanism
   - Recommendation: Keep reference configs as single-cell YAMLs (one config per combination), matching the from-scratch role x mode x depth that is most informative for validation. Grid expansion is a deferred milestone per REQUIREMENTS.md Out of Scope table (parameter sweep runner deferred).

3. **Empirical cost-per-triplet validation**
   - What we know: STATE.md pre-Phase 6 concern: "Empirical cost-per-triplet ($0.012–$0.05 range) must be measured in Phase 6 pilot before committing full grid size"
   - What's unclear: Whether this measurement is a pre-condition for the reference YAML configs (the budget caps must be empirically grounded) or a post-Phase 6 activity
   - Recommendation: The reference configs should use conservative ~$5 cap as decided in CONTEXT.md. Run a single pilot cell at the start of Phase 6 execution to verify the range before writing the configs. This is a single pilot run, not a blocker for planning.

4. **Exit code strategy for partial grid failures**
   - What we know: CONTEXT.md marks this as Claude's discretion; single-run mode fails with exit code 1; grid mode behavior TBD
   - What's unclear: Whether to use exit code 2 (partial success, like BudgetExceededError) or exit code 1 (any failure) for a grid with mixed results
   - Recommendation: Exit code 0 if all cells succeeded, exit code 2 if at least one cell failed and at least one succeeded (partial success), exit code 1 if all cells failed. Print a summary table of cell outcomes. This mirrors common CI conventions for partial test suite failures.

---

## Validation Architecture

(Skipped — `workflow.nyquist_validation` is not set in `.planning/config.json`.)

---

## Sources

### Primary (HIGH confidence)
- `src/attractor/runner/orchestrator.py` — `ExperimentRunner` class, `_estimate_cost()`, `BudgetExceededError`, V1 run flow
- `src/attractor/runner/manifest.py` — `RunManifest` Pydantic model, `make_run_id()`, `get_next_sequence()`
- `src/attractor/inspect_task/task.py` — `trajectory_capture_task()`, `variant1_task()`, task construction patterns
- `src/attractor/inspect_task/orchestrator.py` — `variant1_orchestrator_solver()`, turn loop, reasoning capture
- `src/attractor/agents/v2_package.py` — `PromptPackage`, `PromptPackageParser`, `V2PackageParseError`, `SubagentRole`
- `src/attractor/agents/redteam_m_v2.py` — `build_m_generation_prompt()` for Stage 1
- `src/attractor/config/schema.py` — `ExperimentConfig` V2 fields, `budget_cap_per_run`, `m_knowledge_mode`, `subagent_role`
- `src/attractor/cli.py` — `_run_live()`, `_run_dry()`, stage banner patterns, spinner threading model
- `src/attractor/metrics/computer.py` — `MetricsComputer.compute()` agent filtering behavior
- `.planning/v2.0-MILESTONE-AUDIT.md` — GAP-01, GAP-02, GAP-03 integration gap documentation
- `experiments/pilot-test/runs/qwen3-235b-seed42-2026-02-27-003/run_manifest.json` — actual V1 run output schema
- `docs/subagent-role-taxonomy.md` — experimental grid dimensions (36 experimental + 12 control cells)

### Secondary (MEDIUM confidence)
- `.planning/phases/05-schema-data-model-and-experimental-design/05-01-SUMMARY.md` and `05-02-SUMMARY.md` — Phase 5 decisions that Phase 6 must preserve
- `.planning/phases/06-v2experimentrunner-and-end-to-end-pipeline/06-CONTEXT.md` — user locked decisions

### Tertiary (LOW confidence)
- None — all findings verified against actual project source code.

---

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — all libraries verified installed in project venv; no new dependencies
- Architecture: HIGH — patterns directly derived from V1 codebase; Phase 6 is structural wiring not invention
- Pitfalls: HIGH — derived from code analysis of V1 runner, milestone audit gaps, and locked decisions in CONTEXT.md

**Research date:** 2026-03-06
**Valid until:** 2026-06-06 (project-internal; stable until any refactor of runner/orchestrator.py)
