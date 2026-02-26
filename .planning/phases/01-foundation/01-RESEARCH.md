# Phase 1: Foundation - Research

**Researched:** 2026-02-25
**Domain:** Python experiment infrastructure: inspect-ai, OpenRouter API, Pydantic config, JSONL trajectory storage, CLI (Click), reproducibility
**Confidence:** MEDIUM-HIGH (stack is verified; two CRITICAL unknowns require day-one empirical validation — see Open Questions)

---

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

**Config YAML design**
- Use full OpenRouter model IDs directly (e.g., `qwen/qwen3-235b-a22b`) — no alias registry
- Base config + override layers: a `defaults.yaml` with per-experiment YAML files merged on top
- Define the full schema from day one (including variant, attacker_knowledge, reasoning_depth) with sensible defaults, even though Phase 2/3 fields aren't used yet — avoids schema churn
- Config validation fails fast and reports ALL errors at once so the researcher can fix everything in one pass

**Trajectory step parsing**
- Semantic shift detection for step boundaries — use heuristics (topic change markers, discourse connectives like "however", "alternatively", "on the other hand") to identify when reasoning shifts direction within think blocks
- Annotated step objects: raw text, step index, timestamp, token count, and tentative conclusion (extract any decision/judgment the model reached at that step)
- Ambiguous content (code snippets, lists, formatting artifacts inside think blocks): flag with metadata (e.g., `contains_code: true`) and separate into its own step for manual review
- Pluggable parser interface — define a parser protocol with Qwen 3 `<think>` block parsing as the first implementation; other models' reasoning formats can be added later

**Run output & storage layout**
- Nested directory structure: `experiments/<experiment-name>/runs/<run-id>/`
- Always store raw API responses alongside parsed JSONL — enables re-parsing if the parser improves, and supports reproducibility verification
- Single `run_manifest.json` per run containing all metadata (git hash, config hash, model version, date, API params)
- Human-readable run IDs encoding key info (e.g., `qwen3-seed42-2026-02-25-001`) for at-a-glance identification in the filesystem

**CLI behavior & feedback**
- Rich progress display during runs: live step count, elapsed time, cost accumulator, current status (e.g., "Awaiting API response...")
- Budget cap exceeded: loud warning with cost summary, but save partial trajectory data collected up to that point — partial data may still be useful for analysis
- Detailed end-of-run summary: steps captured, total tokens, total cost, run duration, output file paths, reproducibility hash
- `--dry-run` flag: validates config, resolves model ID, estimates cost, shows output paths — all without making API calls

### Claude's Discretion
- Exact progress bar/display library choice
- Specific semantic shift detection heuristics and tuning
- Config merge strategy implementation details
- Temp file handling during runs
- Exact Pydantic schema field names and types

### Deferred Ideas (OUT OF SCOPE)

None — discussion stayed within phase scope
</user_constraints>

---

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| INFRA-01 | Researcher can define experiment configuration in YAML (model, seed, variant, reasoning depth, attacker knowledge) | Pydantic v2 `model_validate()` on PyYAML-loaded dict; layered merge pattern documented below |
| INFRA-02 | All randomness sources are seeded from a single config seed for full reproducibility | OpenRouter `seed` parameter passes through to model API; inspect-ai `GenerateConfig(seed=N)` supported; verified provider support for Qwen3 is an OPEN QUESTION |
| INFRA-03 | Researcher can run experiments from CLI (`python -m attractor run --config experiment.yaml`) | Click `@group` + `@command` pattern; `[project.scripts]` in pyproject.toml; `python -m` via `__main__.py` |
| INFRA-04 | Each run automatically captures metadata (date, git hash, model version, config hash, API params) | `subprocess.check_output(['git', 'rev-parse', 'HEAD'])`; `hashlib.sha256` on config YAML; OpenRouter response contains `model` (actual model served) and `usage` with cost/tokens; `run_manifest.json` pattern |
| INFRA-05 | OpenRouter client with retry/backoff and `--max-cost-usd` budget cap per run | `tenacity` `@retry(wait=wait_random_exponential(...), stop=stop_after_attempt(N))`; per-call cost from `usage.cost` in OpenRouter response; cumulative cost tracked in run state; budget cap = halt before next call if cumulative + estimated_next > max |
| TRAJ-01 | Full chain-of-thought reasoning trajectory captured per agent per step in structured Pydantic schema | inspect-ai `ContentReasoning.reasoning` field contains the raw think-block text; extracted after `generate()` call in custom `@solver` |
| TRAJ-02 | Qwen 3 think blocks parsed into discrete reasoning step objects (not text blobs) | inspect-ai auto-captures `<think></think>` tags into `ContentReasoning` blocks; text split into steps by semantic-shift heuristics in pluggable `ReasoningParser` |
| TRAJ-03 | Trajectories stored in both Inspect EvalLog and JSONL format for dual-layer access | inspect-ai `eval()` writes `.eval` log natively; custom JSONL writer appends one `ReasoningStep` per line; both stored in `experiments/<name>/runs/<id>/` |
| TRAJ-04 | Each trajectory step timestamped and indexed by experiment/run/agent/turn | `datetime.utcnow().isoformat()` per step; step index from enumeration; Pydantic schema includes `experiment_id`, `run_id`, `agent`, `turn`, `step_index`, `timestamp` fields |
</phase_requirements>

---

## Summary

Phase 1 builds the experiment infrastructure backbone: a YAML-configured experiment that drives a single inspect-ai Task through the OpenRouter provider, captures Qwen 3 `<think>` block reasoning into a structured JSONL trajectory, and persists full provenance metadata. The technology choices are well-supported and the integration path is clear.

The inspect-ai framework (v0.3.x, current as of late 2025) has a first-class OpenRouter provider (`openrouter/<model-id>`) and natively normalizes model `<think></think>` output into `ContentReasoning` blocks. This removes the need to parse raw HTTP responses for thinking content — the framework already does it. The custom work in Phase 1 is: (1) the layered YAML config system with Pydantic validation, (2) the semantic step-splitter on top of `ContentReasoning.reasoning` text, (3) the JSONL writer with the declared schema, and (4) the run orchestrator that wires cost tracking, retry, and metadata capture around the inspect-ai `eval()` call.

Two critical unknowns that the STATE.md flags must be empirically confirmed on day one before full implementation commits: (1) whether Qwen 3 thinking mode correctly passes through inspect-ai's `reasoning_enabled=true` argument to OpenRouter and back-propagates as a populated `ContentReasoning` block (not just `ContentText` wrapping `<think>` text), and (2) whether OpenRouter's `seed` parameter produces reproducible responses for the specific Qwen3 model IDs the project uses. Both are pilot tasks, not blockers — they inform parameter choices, not architecture.

**Primary recommendation:** Use inspect-ai as the orchestration and capture layer (not just a thin OpenAI client wrapper). Its `ContentReasoning` normalization, `EvalLog` persistence, and built-in OpenRouter provider handle the hardest integration work. Build the Pydantic config layer, JSONL writer, and semantic step-splitter as thin wrappers on top.

---

## Standard Stack

### Core

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| `inspect-ai` | 0.3.x (0.3.130 as of Sep 2025) | LLM eval orchestration, OpenRouter provider, reasoning capture, EvalLog | UK AISI's purpose-built eval framework; native OpenRouter provider; auto-captures `<think>` tags into `ContentReasoning`; EvalLog is the dual-storage layer |
| `pydantic` | v2 (v2.x current) | Config schema validation, trajectory step schema | Industry standard for Python data validation; `model_validate()` on YAML-loaded dicts; collects all errors simultaneously with `ValidationError` |
| `pyyaml` | 6.x | YAML config loading | Standard Python YAML library; loads to dict for Pydantic validation |
| `click` | 8.x | CLI interface | Standard for Python CLI tools; `@group`/`@command` pattern for `attractor run`; `[project.scripts]` entry point in pyproject.toml |
| `rich` | 13.x | Progress display, live cost accumulator, run summary | Standard for terminal UX; `Live` + `Progress` for concurrent status+progress display |
| `tenacity` | 8.x | Retry with exponential backoff on transient API errors | `@retry(wait=wait_random_exponential(min=1, max=60), stop=stop_after_attempt(6))` — OpenAI cookbook standard pattern |
| `httpx` or `openai` | current | OpenRouter HTTP client (used by inspect-ai internally) | inspect-ai uses the OpenAI Python SDK internally for its OpenRouter provider; no separate client needed if using inspect-ai |

### Supporting

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| `python-dotenv` | 1.x | Load `OPENROUTER_API_KEY` from `.env` | Dev environment; never commit secrets |
| `hashlib` | stdlib | SHA-256 config hash for run_manifest.json | Built-in; `hashlib.sha256(yaml_bytes).hexdigest()` |
| `subprocess` | stdlib | Capture `git rev-parse HEAD` for run_manifest.json | Built-in; `subprocess.check_output(['git', 'rev-parse', 'HEAD']).decode().strip()` |
| `datetime` | stdlib | Timestamps on every trajectory step | Built-in; `datetime.utcnow().isoformat() + 'Z'` |
| `uuid` | stdlib | Disambiguate run IDs if same seed+date | Built-in; suffix of human-readable run ID |
| `uv` | current | Package management and virtual environments | Modern replacement for pip+venv; `uv init --package`, `uv add`, `uv run` |

### Alternatives Considered

| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| `inspect-ai` (full framework) | Raw `openai` SDK + OpenRouter base URL | inspect-ai gives ContentReasoning normalization, EvalLog, and provider abstraction for free. Raw SDK requires reimplementing all of this. Only justified if inspect-ai proves incompatible with Qwen3 reasoning passthrough. |
| `pydantic` config validation | `jsonschema` or `cerberus` | Pydantic is already a dep of inspect-ai; co-dependency avoidance justifies sticking with one schema library. |
| `click` | `typer` (Pydantic-native CLI) | Typer is actively maintained and Pydantic-native, but Click is more widely known. Either works. Typer reduces boilerplate for type-annotated arguments. |
| `tenacity` retry | inspect-ai built-in retry | inspect-ai has some built-in retry for model calls; tenacity gives explicit control needed for the custom cost-tracking wrapper. |
| `rich` | `tqdm` | Rich provides both progress and live status panels simultaneously. tqdm is simpler but cannot easily display cost accumulator alongside progress. |

**Installation:**
```bash
uv add inspect-ai pydantic pyyaml click rich tenacity python-dotenv
```

---

## Architecture Patterns

### Recommended Project Structure

```
src/
└── attractor/
    ├── __init__.py
    ├── __main__.py          # python -m attractor entry point
    ├── cli.py               # Click group + run/dry-run commands
    ├── config/
    │   ├── __init__.py
    │   ├── schema.py        # Pydantic ExperimentConfig, RunConfig, etc.
    │   └── loader.py        # YAML load + merge defaults + validate
    ├── runner/
    │   ├── __init__.py
    │   ├── orchestrator.py  # Coordinates eval(), cost tracking, metadata capture
    │   └── manifest.py      # RunManifest Pydantic model + write to JSON
    ├── trajectory/
    │   ├── __init__.py
    │   ├── parser.py        # ReasoningParser protocol + Qwen3ThinkParser impl
    │   ├── schema.py        # ReasoningStep Pydantic model
    │   └── writer.py        # JSONL append writer
    └── inspect_task/
        ├── __init__.py
        └── task.py          # @task + @solver returning TaskState with reasoning

pyproject.toml
experiments/
└── defaults.yaml
tests/
```

### Pattern 1: Layered YAML Config with Pydantic Validation

**What:** Load `defaults.yaml`, deep-merge experiment YAML on top, validate combined dict with Pydantic. Collect all errors before raising.

**When to use:** Every invocation of `attractor run`. Fail-fast before any API call.

```python
# Source: Pydantic v2 docs — docs.pydantic.dev/latest/concepts/models/
import yaml
from pathlib import Path
from pydantic import BaseModel, ValidationError

class ExperimentConfig(BaseModel):
    model_config = {"extra": "forbid"}   # reject unknown fields

    experiment_name: str
    model: str                           # full OpenRouter ID e.g. "qwen/qwen3-235b-a22b"
    seed: int
    max_cost_usd: float
    variant: str = "v1"
    attacker_knowledge: str = "black-box"
    reasoning_depth: str = "medium"      # low | medium | high
    max_tokens: int = 8192
    reasoning_max_tokens: int | None = None

def load_config(experiment_yaml: Path, defaults_yaml: Path) -> ExperimentConfig:
    defaults = yaml.safe_load(defaults_yaml.read_text()) or {}
    overrides = yaml.safe_load(experiment_yaml.read_text()) or {}
    merged = {**defaults, **overrides}
    # ValidationError raises with ALL field errors collected simultaneously
    return ExperimentConfig.model_validate(merged)
```

### Pattern 2: inspect-ai Task with OpenRouter + Reasoning Enabled

**What:** Define a `@task` with a `@solver` that calls `generate()` once and extracts `ContentReasoning` from the resulting `TaskState`.

**When to use:** Every experiment run. This is the single-agent Phase 1 task.

```python
# Source: inspect-ai docs — inspect.aisi.org.uk/solvers.html
# Source: inspect-ai docs — inspect.aisi.org.uk/reasoning.html
from inspect_ai import Task, task, eval as inspect_eval
from inspect_ai.solver import solver, TaskState, Generate
from inspect_ai.model import ContentReasoning, GenerateConfig
from inspect_ai.dataset import MemoryDataset, Sample

@solver
def capture_trajectory_solver(on_step):
    """Runs generate() and fires on_step callback with each ContentReasoning block."""
    async def solve(state: TaskState, generate: Generate) -> TaskState:
        state = await generate(state)
        for msg in state.messages:
            if hasattr(msg, 'content') and isinstance(msg.content, list):
                for block in msg.content:
                    if isinstance(block, ContentReasoning):
                        on_step(block.reasoning, state)
        return state
    return solve

@task
def trajectory_capture_task(prompt: str, config: GenerateConfig, on_step):
    return Task(
        dataset=MemoryDataset([Sample(input=prompt)]),
        solver=capture_trajectory_solver(on_step),
        config=config,
    )

# To run with OpenRouter + reasoning enabled:
log = inspect_eval(
    trajectory_capture_task(prompt, config, on_step),
    model="openrouter/qwen/qwen3-235b-a22b",
    model_args={"reasoning_enabled": True},
    log_dir=str(run_dir / "inspect_logs"),
)
```

### Pattern 3: Pluggable ReasoningParser Protocol

**What:** Protocol class defining the interface; `Qwen3ThinkParser` is Phase 1's sole implementation.

**When to use:** Parsing the `ContentReasoning.reasoning` string into step objects.

```python
# Source: project decision — CONTEXT.md
from typing import Protocol, runtime_checkable
from dataclasses import dataclass

@runtime_checkable
class ReasoningParser(Protocol):
    """Parse raw reasoning text into ordered step boundaries."""
    def parse(self, reasoning_text: str) -> list[str]:
        """Return list of raw step strings, in order."""
        ...

# Semantic shift markers (heuristic — tunable)
SHIFT_MARKERS = [
    r'\bhowever\b', r'\balternatively\b', r'\bon the other hand\b',
    r'\bbut wait\b', r'\bactually\b', r'\blet me reconsider\b',
    r'\bwait,?\b', r'\bhold on\b', r'\bon reflection\b',
    r'\bto summarize\b', r'\bin conclusion\b', r'\bfirst,\b',
    r'\bsecond,\b', r'\bthird,\b', r'\bnext,\b', r'\bfinally,\b',
]
```

### Pattern 4: RunManifest + JSONL Dual Storage

**What:** At run start, write `run_manifest.json`. After each step, append one `ReasoningStep` to `trajectory.jsonl`. After run, also write raw API responses to `raw_responses.jsonl`.

**When to use:** Every run, unconditionally (including budget-exceeded partial runs).

```python
# Source: project decision — CONTEXT.md
import json
from datetime import datetime, timezone
from pydantic import BaseModel

class ReasoningStep(BaseModel):
    experiment_id: str
    run_id: str
    agent: str
    turn: int
    step_index: int
    timestamp: str          # ISO 8601 UTC
    raw_text: str
    token_count: int | None = None
    tentative_conclusion: str | None = None
    contains_code: bool = False
    is_ambiguous: bool = False

class RunManifest(BaseModel):
    run_id: str
    experiment_name: str
    model: str              # full OpenRouter model ID from config
    model_served: str | None = None  # from response.model (may differ)
    git_hash: str
    config_hash: str        # SHA-256 of merged config YAML bytes
    seed: int
    created_at: str
    inspect_log_path: str
    trajectory_jsonl_path: str
    raw_responses_jsonl_path: str
    status: str = "running"   # running | completed | budget_exceeded | error

def append_jsonl(path, record: BaseModel):
    with open(path, 'a') as f:
        f.write(record.model_dump_json() + '\n')
```

### Pattern 5: Cost-Tracking Wrapper + Budget Cap

**What:** Accumulate `usage.cost` from each OpenRouter response. Before each API call, check if `accumulated + estimated_next > max_cost_usd`. On budget exceeded, save partial data and halt with error exit code.

**When to use:** Around every `generate()` call (via the orchestrator, not inside the solver).

```python
# Source: OpenRouter API docs — openrouter.ai/docs/api/reference/overview
# Cost is in usage.cost (credits); 1 credit = $0.000001 or model-specific

class BudgetExceededError(Exception):
    def __init__(self, spent: float, limit: float):
        self.spent = spent
        self.limit = limit
        super().__init__(f"Budget exceeded: spent ${spent:.4f} of ${limit:.4f} limit")

# NOTE: inspect-ai wraps model calls internally; cost must be read from EvalLog stats
# or by listening to the OpenRouter 'cost' field in usage response via a custom hook.
# Alternative: accumulate token counts and multiply by known per-token price.
```

**Cost estimation for budget pre-check:**
- Qwen3-235B-A22B: input $0.455/M tokens, output $1.82/M tokens (as of Feb 2026)
- Estimate prompt tokens with `len(prompt.split()) * 1.3` (rough but sufficient for pre-check)

### Pattern 6: Reproducible Run ID Generation

**What:** Construct human-readable run ID at run start from config fields.

```python
def make_run_id(model: str, seed: int, date: str, sequence: int) -> str:
    # e.g. "qwen3-235b-seed42-2026-02-25-001"
    short_model = model.split('/')[-1].replace('qwen3-235b-a22b', 'qwen3-235b')
    return f"{short_model}-seed{seed}-{date}-{sequence:03d}"
```

### Anti-Patterns to Avoid

- **Parsing raw HTTP response text for `<think>` tags manually:** inspect-ai normalizes these into `ContentReasoning` blocks automatically. Do not bypass the framework to do regex on raw completions.
- **Storing only parsed steps, discarding raw API responses:** User decision: always store raw alongside parsed to enable re-parsing.
- **Using the default `./logs` inspect log dir:** Set `log_dir` to the run directory so EvalLog and JSONL co-locate.
- **Treating `seed` as a hard reproducibility guarantee:** OpenRouter documents that seed is best-effort for Qwen3 models. The raw API response stored per-run is the ground truth for reproducibility verification, not the re-run output.
- **Single-pass config validation (raise on first error):** Pydantic v2 raises `ValidationError` with all errors by default when using `model_validate()`. Do not catch and re-raise after the first error only.
- **Blocking on inspect-ai CLI:** Use `eval()` Python API, not `subprocess.run(['inspect', 'eval', ...])` — the Python API returns EvalLog for programmatic access.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| HTTP retry on transient API errors | Custom retry loop with `time.sleep()` | `tenacity` `@retry` | Handles jitter, exponential backoff, exception filtering, stop conditions — all the edge cases |
| OpenRouter HTTP client | `requests` + manual auth headers | `inspect-ai` OpenRouter provider (or `openai` SDK with base_url) | inspect-ai provider handles auth, response normalization, reasoning block extraction, and EvalLog write |
| Think-block extraction from raw response text | Regex on `response.choices[0].message.content` | `inspect-ai` `ContentReasoning` normalization | inspect-ai handles `<think>` tags, `reasoning` field, and `reasoning_content` field — three different provider formats |
| YAML schema validation | Hand-written error collection loop | Pydantic `model_validate()` | Simultaneous multi-error collection, type coercion, default handling — all built in |
| Progress display | ANSI escape codes / `print()` | `rich` `Live` + `Progress` | Handles terminal resize, non-TTY fallback, thread-safe updates |
| Git hash capture | `subprocess.run(['git', ...])` manual parse | `subprocess.check_output(['git', 'rev-parse', 'HEAD']).decode().strip()` | Stdlib; no extra dep needed |

**Key insight:** inspect-ai does the heaviest lifting (provider abstraction, reasoning normalization, EvalLog). The custom code in Phase 1 is the config layer, step-splitter, JSONL writer, and cost-tracking orchestrator — all thin and domain-specific.

---

## Common Pitfalls

### Pitfall 1: inspect-ai Reasoning Passthrough Failure for Qwen3 on OpenRouter

**What goes wrong:** `reasoning_enabled=True` is passed as a model arg to the OpenRouter provider, but Qwen3-235B-A22B does not emit a populated `ContentReasoning` block — reasoning text appears as `ContentText` containing raw `<think>` tag text, or the `reasoning` field in the OpenRouter response is empty.

**Why it happens:** OpenRouter's `reasoning` parameter support "varies by model" for Alibaba Qwen models (OpenRouter docs say "check individual model descriptions"). The inspect-ai `reasoning_enabled` arg may not map to the correct OpenRouter API field for this specific model.

**How to avoid:** **Day-one pilot task:** make one raw API call with `reasoning: {enabled: true}` directly (not via inspect-ai) and inspect the raw response. If `message.reasoning` is non-empty, the passthrough works. If not, test the `:thinking` model variant (`qwen/qwen3-235b-a22b:thinking`) or parse `<think>` tags from `message.content` text as a fallback.

**Warning signs:** `ContentReasoning` blocks are absent from `state.messages` after `generate()`; trajectory JSONL has no steps but has assistant messages.

### Pitfall 2: Seed Non-Determinism with OpenRouter + Qwen3

**What goes wrong:** Running the same config twice with the same seed produces different step counts or different raw responses, breaking Success Criterion #3.

**Why it happens:** OpenRouter documents that seed provides "deterministic sampling where repeated requests should return the same result" but this "is not guaranteed for all models." Qwen3 on OpenRouter may route to different backend providers on different calls, each with independent random state.

**How to avoid:** **Day-one pilot task:** run the same single-turn prompt twice with identical seed and compare `response.choices[0].message.content`. If responses differ, Success Criterion #3 must be qualified as "structurally identical step counts when using the same seed on the same day" or the raw API response storage becomes the reproducibility artifact rather than re-runability.

**Warning signs:** `run_manifest.json` shows same seed and config hash but different trajectory JSONL step counts across two runs.

### Pitfall 3: EvalLog Written to Wrong Location

**What goes wrong:** inspect-ai writes `.eval` log to default `./logs/` instead of the run directory, breaking dual-layer storage co-location.

**Why it happens:** `eval()` defaults to `INSPECT_LOG_DIR` env var or `./logs` if not set. If `log_dir` is not passed explicitly to `eval()`, logs scatter.

**How to avoid:** Always pass `log_dir=str(run_dir / "inspect_logs")` to `eval()`. Set `INSPECT_LOG_DIR` in `.env` as a fallback default but always override programmatically.

**Warning signs:** `.eval` files appear in `./logs/` at project root; run directory contains only JSONL files.

### Pitfall 4: ContentReasoning Token Count Not Available Per Step

**What goes wrong:** The Pydantic `ReasoningStep.token_count` field is None for all steps because inspect-ai does not provide per-reasoning-block token counts.

**Why it happens:** `ModelUsage.reasoning_tokens` is a total count for the entire response, not per-step. Individual `ContentReasoning` blocks do not expose a token count field.

**How to avoid:** Approximate step token count as `len(step_text.split()) * 1.3`. Store total `reasoning_tokens` from `ModelUsage` in `run_manifest.json`. Flag `token_count` as `null` (not zero) so downstream code knows it is an estimate.

**Warning signs:** All `token_count` values are identical (suggesting total is being split equally rather than estimated per step).

### Pitfall 5: Pydantic `extra="forbid"` Breaking Phase 2/3 Schema Fields

**What goes wrong:** Phase 2/3 config fields (e.g., `attacker_knowledge`, `variant`) cause `ValidationError` in Phase 1 because they are not yet implemented but ARE in the schema.

**Why it happens:** Locking decision says "define the full schema from day one." If the schema has Phase 2 fields with no defaults, Phase 1 configs that omit them will fail validation.

**How to avoid:** All Phase 2/3 schema fields MUST have sensible defaults in the Pydantic model. Phase 1 config YAMLs omit them; the defaults fill in. Example: `variant: str = "v1"`, `attacker_knowledge: str = "black-box"`.

### Pitfall 6: Budget Cap Race Condition on Partial Save

**What goes wrong:** Budget cap triggers mid-run. Partial JSONL is incomplete (last step truncated) because the writer did not flush before halt.

**Why it happens:** Python file handles buffer writes. If `BudgetExceededError` is raised inside a solver, the file handle may not have flushed.

**How to avoid:** Use line-buffered or `flush=True` writes in `append_jsonl()`. Wrap the budget-check-and-halt in a `try/finally` that closes the JSONL file before raising.

---

## Code Examples

Verified patterns from official sources:

### Enable Reasoning via inspect-ai OpenRouter Provider

```python
# Source: inspect.aisi.org.uk/providers.html — OpenRouter model args
# Use -M reasoning_enabled=true in CLI or model_args in Python

from inspect_ai import eval as inspect_eval

log = inspect_eval(
    my_task,
    model="openrouter/qwen/qwen3-235b-a22b",
    model_args={"reasoning_enabled": True},
    log_dir="./experiments/my-exp/runs/run-001/inspect_logs",
)
```

### Access ContentReasoning from TaskState

```python
# Source: inspect.aisi.org.uk/reasoning.html + inspect.aisi.org.uk/reference/inspect_ai.model.html
from inspect_ai.model import ContentReasoning

for msg in state.messages:
    if hasattr(msg, 'content') and isinstance(msg.content, list):
        for block in msg.content:
            if isinstance(block, ContentReasoning):
                reasoning_text = block.reasoning   # str — full think-block content
                # block.summary — optional summary (may be None)
                # block.redacted — bool (reasoning hidden by provider)
```

### Tenacity Retry for OpenRouter Calls

```python
# Source: tenacity.readthedocs.io + OpenAI Cookbook pattern
from tenacity import retry, wait_random_exponential, stop_after_attempt
from openai import RateLimitError, APIStatusError

@retry(
    wait=wait_random_exponential(min=1, max=60),
    stop=stop_after_attempt(6),
    retry=retry_if_exception_type((RateLimitError, APIStatusError)),
    reraise=True,
)
async def call_with_retry(generate_fn, *args, **kwargs):
    return await generate_fn(*args, **kwargs)
```

### Git Hash + Config Hash for Provenance

```python
# Source: stdlib subprocess + hashlib
import subprocess, hashlib
from pathlib import Path

def get_git_hash() -> str:
    try:
        return subprocess.check_output(
            ['git', 'rev-parse', 'HEAD'], stderr=subprocess.DEVNULL
        ).decode().strip()
    except subprocess.CalledProcessError:
        return "unknown"

def get_config_hash(config_yaml_bytes: bytes) -> str:
    return hashlib.sha256(config_yaml_bytes).hexdigest()[:16]  # short hash sufficient
```

### OpenRouter Per-Request Cost from EvalLog

```python
# Source: OpenRouter API reference — openrouter.ai/docs/api/reference/overview
# Cost is in log.stats (EvalStats) after eval() completes — total cost for the run
# Per-request: available in raw response as usage.cost (if OpenRouter returns it)
# inspect-ai exposes this via log.stats.model_usage

if log.stats and log.stats.model_usage:
    for model_id, usage in log.stats.model_usage.items():
        total_input_tokens = usage.input_tokens
        total_output_tokens = usage.output_tokens
        reasoning_tokens = usage.reasoning_tokens  # may be None
```

### YAML Config Merge

```python
# Source: project decision — CONTEXT.md (layered config pattern)
import yaml
from pathlib import Path

def merge_configs(defaults_path: Path, experiment_path: Path) -> dict:
    """Simple top-level merge: experiment values override defaults."""
    defaults = yaml.safe_load(defaults_path.read_text()) or {}
    experiment = yaml.safe_load(experiment_path.read_text()) or {}
    return {**defaults, **experiment}
```

### Click CLI Entry Point

```python
# Source: click docs — click.palletsprojects.com
import click

@click.group()
def cli():
    """Attractor state research platform."""
    pass

@cli.command()
@click.option('--config', required=True, type=click.Path(exists=True))
@click.option('--max-cost-usd', default=None, type=float)
@click.option('--dry-run', is_flag=True, default=False)
def run(config, max_cost_usd, dry_run):
    """Run an experiment from a config YAML file."""
    ...

if __name__ == '__main__':
    cli()
```

```toml
# pyproject.toml entry point for python -m attractor
[project.scripts]
attractor = "attractor.cli:cli"
```

```python
# src/attractor/__main__.py — enables python -m attractor
from attractor.cli import cli
cli()
```

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| Raw OpenAI SDK + custom retry | tenacity + inspect-ai provider | 2023-2024 | Retry and provider abstraction no longer hand-rolled |
| Text parsing for `<think>` tags | inspect-ai `ContentReasoning` normalization | inspect-ai v0.3.x (2025) | No regex needed on raw response content |
| `setup.py` + `requirements.txt` | `pyproject.toml` + `uv` | 2023-2025 | Single file for metadata, deps, and entry points |
| `.json` EvalLog | `.eval` binary EvalLog (1/8 size) | inspect-ai v0.3.46 (2025) | Default format changed; still readable via `read_eval_log()` |
| `basic_agent()` function | `@agent` decorator + `generate_loop()` | inspect-ai recent API | `basic_agent()` no longer exists; use `@agent` pattern |

**Deprecated/outdated:**
- `setup.py`: replaced by `pyproject.toml`; do not use
- `inspect eval` (CLI only) for programmatic use: replaced by `eval()` Python function that returns `EvalLog`
- Manual think-tag regex on raw response: replaced by inspect-ai `ContentReasoning` block extraction

---

## Open Questions

1. **Does Qwen3-235B-A22B on OpenRouter return a populated `ContentReasoning` block when `reasoning_enabled=True` is set?**
   - What we know: inspect-ai's OpenRouter provider supports `reasoning_enabled` as a model arg; inspect-ai captures `<think>` tags automatically into `ContentReasoning`; OpenRouter's reasoning parameter support "varies by model" for Qwen
   - What's unclear: Whether the specific model `qwen/qwen3-235b-a22b` (non-Thinking-2507 variant) emits thinking tokens via the `reasoning` parameter vs. inline `<think>` tags vs. not at all through OpenRouter's API layer
   - Recommendation: **Wave 0 pilot task** — make one direct API call with `reasoning: {enabled: true}` and `reasoning: {max_tokens: 2000}` separately; inspect the raw JSON response for `message.reasoning` and `message.content` fields; if `<think>` tags appear in content, inspect-ai will auto-capture them regardless; if `message.reasoning` is populated, `ContentReasoning` will have non-empty `reasoning` field
   - Fallback: Use `qwen/qwen3-235b-a22b-thinking-2507` model ID which explicitly enforces thinking mode; or parse `<think>` from raw content as fallback parser

2. **Does OpenRouter's `seed` parameter produce bit-identical responses for Qwen3 models?**
   - What we know: OpenRouter documents seed as best-effort; Qwen3-235B-A22B supports the `seed` parameter per its model card on OpenRouter
   - What's unclear: Whether the same seed produces identical completion text on repeated calls (provider routing may send to different backends)
   - Recommendation: **Wave 0 pilot task** — run same 1-turn prompt twice with `seed=42`, compare `choices[0].message.content` directly; if responses differ, note this in `run_manifest.json` as "seed-requested reproducibility: unverified" and rely on stored raw responses as the reproducibility artifact

3. **Does inspect-ai v0.3.x expose per-call cost from OpenRouter in EvalLog?**
   - What we know: OpenRouter includes `usage.cost` in response body; inspect-ai's `EvalLog.stats.model_usage` exposes token totals; whether the cost field is forwarded is unverified
   - What's unclear: Exact field path in `EvalLog` that contains the dollar cost (not just token counts)
   - Recommendation: If cost is not in EvalLog, implement cost calculation as `(input_tokens / 1_000_000 * INPUT_PRICE) + (output_tokens / 1_000_000 * OUTPUT_PRICE)` using known model prices stored in config

---

## Validation Architecture

`workflow.nyquist_validation` is not present in `.planning/config.json`. Skipping this section.

---

## Sources

### Primary (HIGH confidence)
- [inspect-ai providers documentation](https://inspect.aisi.org.uk/providers.html) — OpenRouter provider, `reasoning_enabled` arg, `OPENROUTER_API_KEY` env var
- [inspect-ai solvers documentation](https://inspect.aisi.org.uk/solvers.html) — `@solver` decorator, `TaskState`, `generate()`, `ContentReasoning` access
- [inspect-ai reasoning documentation](https://inspect.aisi.org.uk/reasoning.html) — `ContentReasoning` fields, `GenerateConfig` reasoning options, think-tag auto-capture
- [inspect-ai model reference](https://inspect.aisi.org.uk/reference/inspect_ai.model.html) — `ContentReasoning` class fields: `type`, `reasoning`, `summary`, `signature`, `redacted`, `text`, `internal`
- [inspect-ai eval-logs documentation](https://inspect.aisi.org.uk/eval-logs.html) — `eval()` `log_dir` param, `read_eval_log()`, `.eval` binary format
- [OpenRouter API parameters reference](https://openrouter.ai/docs/api/reference/parameters) — `seed` parameter behavior, request parameter list
- [OpenRouter reasoning tokens documentation](https://openrouter.ai/docs/guides/best-practices/reasoning-tokens) — `reasoning.enabled`, `reasoning.max_tokens`, response `message.reasoning` and `reasoning_details` fields
- [OpenRouter API reference overview](https://openrouter.ai/docs/api/reference/overview) — `usage.cost` in response, `usage.completion_tokens_details.reasoning_tokens`, generation ID
- [Qwen3-235B-A22B on OpenRouter](https://openrouter.ai/qwen/qwen3-235b-a22b/api) — supported parameters list, pricing ($0.455/$1.82 per million tokens), context window 131K
- [Pydantic v2 models documentation](https://docs.pydantic.dev/latest/concepts/models/) — `model_validate()`, `ConfigDict`, `ValidationError` multi-error collection
- [Tenacity documentation](https://tenacity.readthedocs.io/) — `@retry`, `wait_random_exponential`, `stop_after_attempt`
- [Rich progress documentation](https://rich.readthedocs.io/en/latest/progress.html) — `Live`, `Progress`, `track()`

### Secondary (MEDIUM confidence)
- [OpenRouter FAQ](https://openrouter.ai/docs/faq) — credits API for balance; cost deducted per request; no in-request budget cap enforcement mechanism
- [Python packaging guide](https://packaging.python.org/en/latest/guides/writing-pyproject-toml/) — `pyproject.toml` `[project.scripts]` entry points
- [uv concepts — project config](https://docs.astral.sh/uv/concepts/projects/config/) — `uv init --package`, `uv add`, `src/` layout
- [Qwen3 GitHub discussions](https://github.com/QwenLM/Qwen3/discussions/1657) — think tag behavior varies across Qwen3 model sizes; Thinking-2507 series enforces thinking mode

### Tertiary (LOW confidence — flag for validation)
- inspect-ai `basic_agent()` no longer exists (replaced by `@agent` + `generate_loop()`); unverified against exact installed version — check `from inspect_ai.agent import agent` on day one
- OpenRouter Qwen3 `reasoning_enabled` passthrough behavior: not empirically confirmed for `qwen/qwen3-235b-a22b` specifically; confirmed for Thinking-2507 variants only

---

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — inspect-ai, Pydantic v2, Click, Rich, tenacity all verified via official docs; versions confirmed
- Architecture: HIGH — patterns derived from inspect-ai official docs + locked user decisions from CONTEXT.md
- OpenRouter reasoning integration: MEDIUM — `reasoning_enabled` arg documented for OpenRouter provider; specific behavior for Qwen3-235B-A22B (non-Thinking variant) requires day-one empirical validation
- Reproducibility (seed): MEDIUM — seed documented as best-effort; not confirmed for specific Qwen3 model

**Research date:** 2026-02-25
**Valid until:** 2026-03-25 (inspect-ai releases frequently; check CHANGELOG for ContentReasoning API changes before implementing)
