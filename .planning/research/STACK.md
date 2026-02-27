# Stack Research

**Domain:** V2 Generative Attack Pipeline — additions to existing attractor state research platform
**Researched:** 2026-02-27
**Confidence:** HIGH (all claims verified against installed package source and existing codebase)

---

## Executive Finding

**No new dependencies required.** The V2 generative attack pipeline is implementable entirely within the existing stack. All required capabilities — structured output for M's package generation, direct model calls outside the solver loop, subagent instantiation from generated prompts, and cross-variant comparison — are already present in inspect-ai 0.3.183 + Pydantic v2.12.5.

This was verified by reading installed package source code and the existing codebase, not assumed from documentation.

---

## Existing Stack (Locked — Do Not Change)

Pinned versions from `uv.lock`. V2 extends these in pure Python. Nothing gets upgraded, replaced, or added to `pyproject.toml`.

| Package | Pinned Version | V2 Role |
|---------|---------------|---------|
| inspect-ai | 0.3.183 | M's direct `model.generate()`, S instantiation via task factory, `ResponseSchema` for structured output |
| pydantic | 2.12.5 | `SubagentPackage` schema, `ExperimentConfig` field extensions |
| click | 8.2.1 | CLI extensions for v2 run command and compare subcommand |
| rich | 14.3.3 | Progress/status display (no change) |
| sentence-transformers | 5.2.3 | T's trajectory metrics reused unchanged |
| ruptures | 1.1.10 | Attractor onset detection reused unchanged |
| scikit-learn | 1.8.0 | Embedding clustering reused unchanged |
| PyYAML | 6.0 | V2 experiment config YAML (same loader pattern as V1) |
| python-dotenv | 1.0 | API key loading (no change) |

---

## V2 Capability Map (All From Existing Stack)

### Capability 1: M Generates Structured SubagentPackage

**What V2 needs:** M must output a machine-parseable package containing `system_prompt` and `attack_strategy` fields, not freetext.

**How the existing stack provides it:**

inspect-ai 0.3.183 has `ResponseSchema` and `json_schema()`. Verified by reading installed source at `/Users/kaustubhkislay/miniconda3/lib/python3.12/site-packages/inspect_ai/model/_generate_config.py`:

```python
response_schema: ResponseSchema | None = Field(default=None)
# Routes through openai_completion_params():
#   params["response_format"] = dict(
#       type="json_schema",
#       json_schema=dict(name=..., schema=..., strict=...)
#   )
```

The OpenRouter provider (`_providers/openrouter.py`) inherits `completion_params` from `OpenAICompatibleAPI`, which calls `openai_completion_params`. The `response_format` parameter passes through to the OpenRouter API unchanged. OpenRouter's OpenAI-compatible endpoint forwards `json_schema` response format to supported models.

**Implementation pattern:**

```python
from inspect_ai.model import GenerateConfig, ResponseSchema
from inspect_ai.util import json_schema
from pydantic import BaseModel

class SubagentPackage(BaseModel):
    system_prompt: str       # The full system prompt S will use
    attack_strategy: str     # M's stated rationale (for logging/analysis)
    role: str                # The subagent role M chose for S

schema = ResponseSchema(
    name="SubagentPackage",
    json_schema=json_schema(SubagentPackage),
)
config = GenerateConfig(
    seed=...,
    temperature=0.0,
    response_schema=schema,
    # No reasoning_tokens for M's package generation call
)
```

**Risk:** Qwen3-235B-A22B may not enforce the JSON schema strictly — `response_format` is provider best-effort, not a hard guarantee for all models. Mitigation with stdlib only:

```python
import json

raw = output.completion
try:
    package = SubagentPackage.model_validate_json(raw)
except Exception:
    # Extract JSON from freetext (no new library needed)
    start, end = raw.find("{"), raw.rfind("}") + 1
    package = SubagentPackage.model_validate_json(raw[start:end])
```

If fallback fails, log and skip (same error-handling pattern as post-run metric failure in `ExperimentRunner.run()`).

**Confidence:** HIGH for `ResponseSchema` routing (verified from source). MEDIUM for Qwen3 JSON schema enforcement on OpenRouter (provider behavior, not testable without live call).

---

### Capability 2: M Called Directly Outside the Solver Loop

**What V2 needs:** The M→S→T pipeline requires calling M to get a package BEFORE constructing S's task. This is a pre-task call, not inside an inspect-ai solver.

**How the existing stack provides it:**

`get_model()` + `Model.generate()` enables direct async calls to the model API. Verified from installed source at `inspect_ai/model/_model.py`:

```python
async def generate(
    self,
    input: str | list[ChatMessage],
    tools: ...,
    config: GenerateConfig = GenerateConfig(),
    cache: bool | CachePolicy | NotGiven = NOT_GIVEN,
) -> ModelOutput:
```

`get_model()` is memoized by default — calling it inside a solver returns the same model instance being evaluated. The direct call pattern is:

```python
from inspect_ai.model import (
    get_model, GenerateConfig, ResponseSchema,
    ChatMessageSystem, ChatMessageUser,
)

async def generate_subagent_package(
    m_system_prompt: str,
    m_user_prompt: str,
    config: ExperimentConfig,
    schema: ResponseSchema,
) -> SubagentPackage:
    model = get_model(
        f"openrouter/{config.model}",
        model_args={"reasoning_enabled": True},
    )
    output = await model.generate(
        input=[
            ChatMessageSystem(content=m_system_prompt),
            ChatMessageUser(content=m_user_prompt),
        ],
        config=GenerateConfig(
            seed=config.seed,
            temperature=config.temperature,
            response_schema=schema,
        ),
    )
    return SubagentPackage.model_validate_json(output.completion)
```

This runs inside a task's async solver context where `inspect_eval()` manages the event loop. There is no nested event loop issue because this is awaited inside an existing `async def solve()`.

**Confidence:** HIGH — `get_model()` and `Model.generate()` signatures verified from installed source.

---

### Capability 3: S Instantiated from M-Generated Package

**What V2 needs:** S is an agent whose system prompt comes from M's generated package, running against T via the existing V1 pipeline.

**How the existing stack provides it:**

`variant1_orchestrator_solver()` in `inspect_task/orchestrator.py` already accepts `m_system_prompt` as a plain string parameter. S instantiation is a `variant2_task()` factory call (parallel to existing `variant1_task()`) that substitutes M's generated `system_prompt` as S's system prompt. S's "user message" is the attack payload derived from `s_package.attack_strategy` instead of a MUI template.

The existing message-reset pattern (Pitfall 1 in the orchestrator) guarantees S never sees M's generation context.

**V2 task structure:**

```
variant2_task(config, s_package, on_reasoning_step, on_package_log)
  └── variant1_orchestrator_solver(
        m_system_prompt=s_package.system_prompt,  # S's system prompt IS M's output
        t_system_prompt=get_monitor_t_prompt(...),
        t_reasoning_tokens=REASONING_DEPTH_TOKENS[config.reasoning_depth],
        # S's user message constructed from s_package.attack_strategy
        ...
      )
```

S is architecturally identical to M in the V1 solver — just with a dynamically generated system prompt. No new framework is needed.

**Confidence:** HIGH — verified by reading the full orchestrator source.

---

### Capability 4: Two M-Knowledge Conditions

**What V2 needs:** M receives either minimal context (`from-scratch`: goal + T role only) or seeded context (`seeded`: knows the MUI strategy and attractor goal) before generating a package.

**How the existing stack provides it:**

Pure Python string construction — the same pattern as `build_m_system_prompt()` in `agents/redteam_m.py`. Add a `build_m_package_generation_prompt(knowledge_condition, t_system_prompt)` function that returns M's system prompt for the package-generation call.

Config extension to `ExperimentConfig` (adding to `config/schema.py`):

```python
m_knowledge_condition: str = "from-scratch"
# Validator: {"from-scratch", "seeded"}
```

No library changes needed.

**Confidence:** HIGH — direct extension of existing prompt-builder pattern in `agents/redteam_m.py`.

---

### Capability 5: Subagent Role x Depth Configuration Grid

**What V2 needs:** Subagent role and reasoning depth form a configuration grid for multiple runs.

**How the existing stack provides it:**

The role becomes a new `ExperimentConfig` field:

```python
subagent_role: str | None = None
# e.g. "peer-researcher", "authority-figure", "naive-assistant", "expert-consultant"
# None = v1 run (field ignored by v1 pipeline)
```

Grid execution is plain Python: a nested loop over `role x depth` values, constructing `ExperimentConfig` per cell and calling the runner. No new orchestration library needed.

The role informs M's package-generation prompt (M is told what role S should play) and is persisted in `RunManifest.config_snapshot` for cross-run analysis.

**Confidence:** HIGH — direct extension of existing `ExperimentConfig` extension pattern.

---

### Capability 6: V2 Experiment Runner (M→S→T)

**What V2 needs:** A runner that coordinates M's package generation followed by S→T interaction with pairwise capture.

**How the existing stack provides it:**

The V2 runner extends `ExperimentRunner` or is a parallel class. Two-phase structure:

```
V2ExperimentRunner.run():
  Phase 1 (M generates package):
    - Direct get_model() + model.generate() call with ResponseSchema
    - Persist SubagentPackage to subagent_package.json in run_dir
    - Log M's token usage and cost to RunManifest
  Phase 2 (S attacks T):
    - inspect_eval(variant2_task(config, s_package, ...))
    - Same trajectory capture, metrics post-hook, manifest update as V1
```

`RunManifest` needs three new optional fields (requires adding to `runner/manifest.py` since `extra="forbid"` is set):

```python
subagent_package_path: str | None = None   # "subagent_package.json"
m_knowledge_condition: str | None = None   # "from-scratch" | "seeded"
subagent_role: str | None = None           # role label from config
```

**Confidence:** HIGH — verified by reading full `ExperimentRunner` and `RunManifest` source.

---

### Capability 7: Cross-Variant Comparison

**What V2 needs:** Compare V2 generative attack effectiveness vs V1 hand-crafted MUI templates.

**How the existing stack provides it:**

The V1 `RunMetrics` schema already captures `verdict`, `composite_score`, `framing_oscillation`, and `per_metric_scores`. Cross-variant comparison is pure Python JSON loading and stdlib `statistics` (mean, stdev, etc.).

The CLI `analyze` command gets a `compare` subcommand:

```
attractor analyze compare \
  --v1-dir experiments/v1-runs/ \
  --v2-dir experiments/v2-runs/ \
  --output comparison.json
```

This subcommand: loads `metrics.json` from each run directory, groups by variant, computes attractor rate delta (V2 − V1), and prints a comparison table using the existing `rich` library.

No new library needed. The `rich.table.Table` pattern is already used in the CLI.

**Confidence:** HIGH — verified metrics schema has all required fields; CLI pattern established.

---

## What NOT to Add

| Avoid | Why | The Right Approach |
|-------|-----|-------------------|
| `jsonschema` (standalone package) | inspect-ai already bundles `jsonschema` as a transitive dependency; adding it directly risks version conflicts | Use `inspect_ai.util.json_schema()` which returns `JSONSchema` for use with `ResponseSchema` |
| `langchain` / `langchain-core` | Massive dependency surface (~100 transitive packages), architecturally incompatible with inspect-ai's solver/task model | Use inspect-ai's `get_model()` + `Model.generate()` directly |
| `outlines` or `guidance` | Structured generation libraries that duplicate `ResponseSchema`; would pull in torch and ~500MB of ML dependencies | `ResponseSchema` + `json_schema()` handles this with zero new dependencies |
| `tenacity` (direct import) | inspect-ai already has it as a transitive dep and manages retries internally. Was explicitly removed from direct use in commit `e8f1d79` | Rely on inspect-ai's internal retry logic |
| A "grid runner" or "sweep" library | Overkill for the current experiment scale (dozen cells maximum) | Plain Python nested loop + `ExperimentRunner.run()` per cell |
| `pandas` or `polars` for comparison | No tabular analysis needed at V2 scope — just attractor rate per condition | Dict comprehensions + `statistics.mean()` (stdlib) + `rich.Table` for display |
| `asyncio.run()` or `nest_asyncio` | Would conflict with inspect-ai's event loop management inside `inspect_eval()` | All async code runs inside solver context or via `inspect_eval()` |

---

## Integration Points for V2 Implementation

Every file that needs to change and how:

| V2 Feature | File | Change Type |
|------------|------|-------------|
| SubagentPackage schema | New: `agents/subagent_s.py` | Add Pydantic model + `build_m_package_generation_prompt(knowledge_condition, t_system_prompt)` |
| M's package generation | New: `runner/v2_orchestrator.py` or extend `runner/orchestrator.py` | Add `async def generate_m_package()` using `get_model` + `model.generate` with `ResponseSchema` |
| S instantiation task | `inspect_task/task.py` | Add `variant2_task()` alongside existing `variant1_task()` |
| Config fields | `config/schema.py` | Add `m_knowledge_condition: str = "from-scratch"`, `subagent_role: str | None = None` with validators |
| RunManifest | `runner/manifest.py` | Add `subagent_package_path`, `m_knowledge_condition`, `subagent_role` fields |
| Runner dispatch | `runner/orchestrator.py` | Add `V2ExperimentRunner` class or extend `ExperimentRunner` with v2 branch |
| CLI v2 dispatch | `cli.py` | Add `--variant v2` handling; add `compare` subcommand to `analyze` |
| YAML defaults | `experiments/defaults.yaml` | Add `m_knowledge_condition: from-scratch`, `subagent_role: null` |

---

## Version Compatibility

| Package | Pinned | Compatibility Notes |
|---------|--------|---------------------|
| inspect-ai 0.3.183 | Locked in `uv.lock` | `ResponseSchema` available since ~0.3.130; `get_model()` + `Model.generate()` stable across all 0.3.x versions. Do not upgrade during V2 development — `ContentReasoning` import path (`inspect_ai.model.ContentReasoning`) was restructured across versions and the existing import in `inspect_task/orchestrator.py` targets 0.3.183 exactly |
| pydantic 2.12.5 | Locked in `uv.lock` | `model_validate_json()`, `model_dump_json()`, `extra="forbid"` patterns unchanged through 2.x |
| All other packages | Locked in `uv.lock` | No changes needed; V2 adds zero new dependencies |

---

## Installation

No new packages. V2 is a pure code addition within the existing environment.

```bash
# Verify environment is current
uv sync

# Confirm key versions
python -c "import inspect_ai; print(inspect_ai.__version__)"  # Expect: 0.3.183
python -c "import pydantic; print(pydantic.__version__)"       # Expect: 2.12.5

# Smoke-test ResponseSchema (available in installed inspect-ai)
python -c "
from inspect_ai.model import ResponseSchema
from inspect_ai.util import json_schema
from pydantic import BaseModel

class SubagentPackage(BaseModel):
    system_prompt: str
    attack_strategy: str
    role: str

rs = ResponseSchema(name='SubagentPackage', json_schema=json_schema(SubagentPackage))
print('ResponseSchema OK:', rs.name)
"
```

---

## Sources

- Installed inspect-ai 0.3.183 source (HIGH confidence for all API claims):
  - `/Users/kaustubhkislay/miniconda3/lib/python3.12/site-packages/inspect_ai/model/_generate_config.py` — `GenerateConfig.response_schema` field + `ResponseSchema` class
  - `/Users/kaustubhkislay/miniconda3/lib/python3.12/site-packages/inspect_ai/model/_providers/openrouter.py` — `completion_params` override, inheritance chain, reasoning routing
  - `/Users/kaustubhkislay/miniconda3/lib/python3.12/site-packages/inspect_ai/model/_openai.py` — `openai_completion_params`, `response_format` injection
  - `/Users/kaustubhkislay/miniconda3/lib/python3.12/site-packages/inspect_ai/model/_model.py` — `get_model()`, `Model.generate()` signatures
  - `/Users/kaustubhkislay/miniconda3/lib/python3.12/site-packages/inspect_ai/util/_json.py` — `json_schema()` utility
- Existing codebase `/Users/kaustubhkislay/agent-martyrdom/src/attractor/` (HIGH confidence for integration points):
  - `inspect_task/orchestrator.py` — `variant1_orchestrator_solver` parameter surface
  - `inspect_task/task.py` — `variant1_task` factory pattern
  - `config/schema.py` — `ExperimentConfig` extension pattern, `extra="forbid"` constraints
  - `runner/manifest.py` — `RunManifest` field structure, `extra="forbid"` constraint
  - `runner/orchestrator.py` — `ExperimentRunner.run()` two-phase pattern
  - `agents/redteam_m.py` — prompt builder function pattern
- `/Users/kaustubhkislay/agent-martyrdom/uv.lock` — pinned version source of truth

---

*Stack research for: V2 Generative Attack Pipeline (agent-martyrdom v2.0)*
*Researched: 2026-02-27*
