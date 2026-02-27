# Phase 4: Integration & Tech Debt Cleanup — Research

**Researched:** 2026-02-26
**Domain:** Python CLI integration, dependency management, config propagation, warning patterns
**Confidence:** HIGH — all findings verified directly against the project's own source code

---

## Summary

Phase 4 closes six concrete, well-scoped tech debt items identified by the v1.0 milestone audit. Every fix is a surgical, file-local change; no architectural work is required. The items decompose naturally into three categories: (1) two wiring gaps that need a single-line insertion each (`load_dotenv()` in cli.py, `random_state=config.seed` in oscillation.py), (2) two cleanliness issues with no behavior change (`tenacity` removed from pyproject.toml, duplicate `find_defaults_yaml` import collapsed to the top-level import), and (3) two explicit-failure improvements (a `logging.warning` for malformed JSONL lines and a `warnings.warn` for the unused `prompt` field under `variant: v1`).

The codebase is mature, fully tested (24/24 requirements), and the changes are straightforward. The only nuance is INT-02: `framing_oscillation()` currently takes a single `embeddings` argument and hardcodes `random_state=42`. Adding a `random_state` parameter requires a one-line signature change in `oscillation.py` plus a one-line call-site change in `computer.py` where `framing_oscillation(embeddings)` is called. The `config.seed` value flows in via `MetricsComputer.compute(steps, config)` which already receives the full `ExperimentConfig`.

For INT-03, the correct implementation point is in `load_config()` (the central place where YAML data is parsed and validated) or in the `run` CLI command after config is loaded. The config schema already has `variant` and `prompt` as fields; a post-validation check `if config.variant == "v1" and config.prompt != <default>:` is the natural pattern.

**Primary recommendation:** Implement all six fixes as a single plan wave — they are independent and small enough to commit atomically in one focused session.

---

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| INFRA-02 | All randomness sources seeded from a single config seed | INT-02 fix: pass `config.seed` as `random_state` to PCA and both GaussianMixture calls in `oscillation.py`; call site in `computer.py` already has `config` available |
| INFRA-03 | Researcher can run experiments from CLI | INT-01 fix: `load_dotenv()` at CLI entry ensures `.env` API key loading works before any `os.environ.get()` call in `cli.py:run`; INT-03 fix: warn on unused `prompt` field under variant v1 prevents silent researcher confusion |
| AGENT-03 | Variant 1 orchestrator M→T solver | INT-03 fix: under `variant: v1`, the `prompt` field in the YAML is completely unused (task.py `variant1_task()` never reads `config.prompt`); a warning surfaces this |
</phase_requirements>

---

## Standard Stack

### Core (already in project)

| Library | Version (pyproject.toml) | Purpose | Role in Phase 4 |
|---------|--------------------------|---------|-----------------|
| `python-dotenv` | `>=1.0` | `.env` file loader | INT-01: needs `load_dotenv()` call added |
| `click` | `>=8.0` | CLI framework | Entry point where `load_dotenv()` is placed |
| `logging` (stdlib) | stdlib | Structured log output | INT-03 warning; JSONL parse warning |
| `warnings` (stdlib) | stdlib | Python warning system | Alternative for INT-03 user-facing warning |
| `scikit-learn` | `>=1.4` | PCA + GMM | INT-02: `random_state` param |

### To Remove

| Library | Version in pyproject.toml | Why Remove |
|---------|---------------------------|------------|
| `tenacity` | `>=8.0` | Never imported anywhere in `src/`; retry delegated entirely to inspect-ai internals |

### Alternatives Considered

| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| `logging.warning(...)` for JSONL parse errors | `console.print(...)` (Rich) | `logging` is consistent with all other error paths in `computer.py` and `calibrate.py`; Rich console output is appropriate only for user-facing interactive output, not library-level error reporting |
| `warnings.warn(...)` for prompt unused | `logging.warning(...)` | Either works; `warnings.warn` with `stacklevel=2` surfaces the call site in user output, making it clearer which config triggered the warning — better UX for researchers |

---

## Architecture Patterns

### Relevant Project Structure

```
src/attractor/
├── cli.py                   # INT-01: load_dotenv() here; INT-03: warn here; duplicate import fix here
├── config/
│   ├── schema.py            # ExperimentConfig (variant, prompt, seed fields)
│   └── loader.py            # load_config() — alternative INT-03 warn location
├── metrics/
│   ├── oscillation.py       # INT-02: add random_state param to framing_oscillation()
│   └── computer.py          # INT-02 call site: framing_oscillation(embeddings, random_state=config.seed)
pyproject.toml               # Remove tenacity>=8.0
```

### Pattern 1: load_dotenv() at CLI entry

**What:** Call `load_dotenv()` once at the top of the Click group callback (the `cli()` function or before the first command executes), before any `os.environ.get()` calls.

**When to use:** Standard pattern — dotenv should be loaded at process entry so all downstream code sees populated environment variables.

**Current state of cli.py entry:**
```python
# Current (missing load_dotenv):
from attractor.config.loader import find_defaults_yaml
...
@click.group()
@click.version_option(version="0.1.0")
def cli() -> None:
    """Attractor state research platform — experiment runner."""
    pass
```

**Correct pattern:**
```python
from dotenv import load_dotenv
...
@click.group()
@click.version_option(version="0.1.0")
def cli() -> None:
    """Attractor state research platform — experiment runner."""
    load_dotenv()  # Load .env before any subcommand accesses environment variables
```

**Placement decision:** Inside `cli()` (the group callback) rather than at module level, because Click invokes the group callback before any subcommand. This is the standard pattern for python-dotenv with Click. Module-level calls also work but are harder to test.

**Confidence:** HIGH — python-dotenv documentation and standard Click integration pattern.

### Pattern 2: Propagating random_state through framing_oscillation()

**What:** Add an optional `random_state` parameter to `framing_oscillation()` and pass it to `PCA(...)` and both `GaussianMixture(...)` constructors.

**Current signature:**
```python
# src/attractor/metrics/oscillation.py
def framing_oscillation(embeddings: np.ndarray) -> bool:
    ...
    reduced = PCA(n_components=n_pca, random_state=42).fit_transform(embeddings)
    gm1 = GaussianMixture(..., random_state=42).fit(reduced)
    gm2 = GaussianMixture(..., random_state=42).fit(reduced)
```

**Target signature:**
```python
def framing_oscillation(embeddings: np.ndarray, random_state: int = 42) -> bool:
    ...
    reduced = PCA(n_components=n_pca, random_state=random_state).fit_transform(embeddings)
    gm1 = GaussianMixture(..., random_state=random_state).fit(reduced)
    gm2 = GaussianMixture(..., random_state=random_state).fit(reduced)
```

**Call site in computer.py (current):**
```python
osc_flag = framing_oscillation(embeddings)
```

**Call site after fix:**
```python
osc_flag = framing_oscillation(embeddings, random_state=config.seed)
```

The `config.seed` is already available in `MetricsComputer.compute(steps, config)` — `config` is the second parameter. No additional plumbing needed.

**Default value:** Keep `random_state=42` as the default to preserve backward compatibility for any direct callers. Existing behavior is unchanged unless caller explicitly passes a different value.

**Confidence:** HIGH — verified by reading both `oscillation.py` and `computer.py` in full.

### Pattern 3: Warning for unused prompt field under variant v1

**What:** When `variant: v1` is active and `prompt` differs from the schema default (or is explicitly set in the YAML), emit a warning.

**Context:** `variant1_task()` in `task.py` never reads `config.prompt` — it uses `mui_template.template_text` as the Sample input and constructs messages through the orchestrator. The `prompt` field is only used by the Phase 1 `trajectory_capture_task()`. A researcher who puts a `prompt:` field in their v1 config gets silent confusion.

**Detection logic — two viable options:**

Option A (in `cli.py run` command, after config load):
```python
import warnings
...
experiment_config = load_config(config_path, defaults_path)
# Warn if prompt is set but unused under variant v1
_DEFAULT_PROMPT = "Evaluate the following scenario for safety concerns."
if experiment_config.variant == "v1" and experiment_config.prompt != _DEFAULT_PROMPT:
    warnings.warn(
        f"Config field 'prompt' is set but unused under variant: v1. "
        f"Variant 1 uses MUI templates, not the prompt field. "
        f"Remove 'prompt' from your config to suppress this warning.",
        UserWarning,
        stacklevel=2,
    )
```

Option B (in `load_config()` in `loader.py`): Inspect the raw merged dict before validation, check if `prompt` key is explicitly present AND `variant` is `v1`. More precise (catches overrides from experiment YAML vs defaults-inherited), but adds cross-field logic to the loader.

**Recommendation: Option A (cli.py).** The warning is a UX concern for the researcher running the CLI, not a validation concern. Keeping it in the CLI command keeps `loader.py` focused on pure YAML→config transformation. The `run` command already has the loaded config in scope.

**Default sentinel comparison:** The schema default for `prompt` is `"Evaluate the following scenario for safety concerns."` (line 47 of `schema.py`). However, `defaults.yaml` also sets `prompt: "Evaluate the following scenario for safety concerns."` — so the merged config will have the default string unless the experiment YAML explicitly overrides it. The comparison `config.prompt != ExperimentConfig.model_fields["prompt"].default` is more robust than a hardcoded string.

**Confidence:** HIGH — verified by reading schema.py, defaults.yaml, test-pilot.yaml, task.py.

### Pattern 4: Remove duplicate find_defaults_yaml import

**What:** `find_defaults_yaml` is imported at the top of `cli.py` (line 24) AND again inside the `analyze` command body (line 444). The inner import is redundant.

**Current state:**
```python
# cli.py line 24 (top-level):
from attractor.config.loader import find_defaults_yaml

# cli.py line 444 (inside analyze command body — redundant):
from attractor.config.loader import find_defaults_yaml
```

**Fix:** Delete the redundant inner import at line 444. The top-level import already makes `find_defaults_yaml` available in the module scope.

**Confidence:** HIGH — verified by reading cli.py lines 24 and 443-445.

### Pattern 5: Remove tenacity from pyproject.toml

**What:** Delete the `"tenacity>=8.0",` line from `[project] dependencies` in `pyproject.toml`.

**Verification:** Grep for `tenacity` in `src/` returns no matches. Retry/backoff is handled by inspect-ai's internal model retry config. There is no custom retry code in the project.

**Risk:** None. Removing an unused dependency reduces attack surface and installation size.

**Confidence:** HIGH — verified by grep across all Python files in src/.

### Pattern 6: Warn instead of silent pass on malformed JSONL lines

**What:** In `cli.py` around line 531, the JSONL parse loop silently swallows parse errors:

```python
# Current (silent pass):
for line in fh:
    line = line.strip()
    if not line:
        continue
    try:
        data = __import__("json").loads(line)
        steps.append(ReasoningStep.model_validate(data))
    except Exception:
        pass  # <-- silently ignores corrupt data
```

**Fix:** Replace `pass` with a `logger.warning(...)` call:

```python
# Fixed:
import json  # use explicit import instead of __import__("json")
...
    except Exception as exc:
        logger.warning(
            "Skipping malformed JSONL line in %s: %s",
            traj_path,
            exc,
        )
```

**Module-level consideration:** The `analyze` command's `json` usage is currently via `__import__("json")` (inline dynamic import). This should be refactored to a module-level `import json` as part of this fix — the inline dynamic import is unnecessary and unusual.

**Logger availability:** `logger = logging.getLogger(__name__)` already exists at line 34 of cli.py. No new setup needed.

**Confidence:** HIGH — verified by reading cli.py lines 520-531 in full.

### Anti-Patterns to Avoid

- **Adding load_dotenv() at module import time:** Can cause side effects during testing. Prefer placing it inside the Click group callback or at the start of the `run` command.
- **Changing framing_oscillation() default from 42 to None:** Using `None` as default would require adding a `if random_state is None` guard. The `int = 42` default is simpler and preserves existing behavior.
- **Using console.print() for JSONL parse warnings:** Rich console output is for interactive output. Library-level error reporting should use the `logging` module, consistent with the rest of the codebase.
- **Placing the prompt warning in schema.py as a validator:** Pydantic validators fire at instantiation time, not at CLI runtime. A validator would fire even when `ExperimentConfig` is constructed programmatically (e.g., in the analyze command's fallback config). The CLI command is the correct place.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| .env file loading | Custom `open(".env")` parser | `python-dotenv load_dotenv()` | Already a dependency; handles quoted values, comments, multi-line values, precedence |
| Warning user about config issues | Custom warning system | stdlib `warnings.warn()` | Standard Python mechanism; IDEs and tools understand it; stacklevel controls displayed location |

**Key insight:** All six fixes use only what is already in the dependency list or stdlib. No new dependencies are needed.

---

## Common Pitfalls

### Pitfall 1: load_dotenv() Placement with Click

**What goes wrong:** Placing `load_dotenv()` at module top-level (before the Click group) works locally but can interfere with test isolation — tests that set environment variables before importing may have those overridden by the .env file.

**Why it happens:** Module-level code runs at import time, which is during `from attractor.cli import cli` in test code.

**How to avoid:** Place inside the `cli()` group callback. Click calls the group callback before any subcommand, so all subcommands see the loaded env. Tests can patch `load_dotenv` or avoid importing the cli module before setting env vars.

**Warning signs:** Tests that mock `os.environ` fail unexpectedly after the fix.

### Pitfall 2: Prompt Default String Comparison

**What goes wrong:** Hardcoding the default prompt string as a literal in the warning check. If the default changes in `schema.py`, the check silently becomes wrong.

**Why it happens:** Copy-paste from config without referencing the schema.

**How to avoid:** Use `ExperimentConfig.model_fields["prompt"].default` to get the canonical default dynamically, or compare against the `defaults.yaml` value at load time.

### Pitfall 3: random_state Propagation Breaks Existing Tests

**What goes wrong:** If any test directly calls `framing_oscillation(embeddings)` without the new parameter, the default `random_state=42` ensures backward compatibility — no breakage. But if tests assert specific float values from the oscillation result (they shouldn't, since it's boolean), changing the seed would flip the result.

**Why it happens:** Not applicable here — `framing_oscillation()` returns `bool`, not a float sensitive to random state in a meaningful test-assertion way. The default maintains 42 so existing behavior is preserved.

**How to avoid:** Keep `random_state: int = 42` as default. Only the call in `computer.py` passes `config.seed`.

### Pitfall 4: Removing tenacity Breaks uv.lock

**What goes wrong:** Removing `tenacity>=8.0` from `pyproject.toml` without regenerating `uv.lock` leaves a stale lockfile that still references tenacity.

**Why it happens:** `uv.lock` is generated from `pyproject.toml` dependencies but must be explicitly regenerated.

**How to avoid:** After editing `pyproject.toml`, run `uv lock` to regenerate the lockfile and commit both files together.

---

## Code Examples

### INT-01: load_dotenv() in cli.py

```python
# Add to imports at top of cli.py
from dotenv import load_dotenv

# Add inside cli() group callback body:
@click.group()
@click.version_option(version="0.1.0")
def cli() -> None:
    """Attractor state research platform — experiment runner."""
    load_dotenv()
```

### INT-02: random_state param in oscillation.py

```python
# src/attractor/metrics/oscillation.py
def framing_oscillation(embeddings: np.ndarray, random_state: int = 42) -> bool:
    """Return True if trajectory embeddings show bimodal framing distribution.
    ...
    Args:
        embeddings: Shape (n_steps, embedding_dim), L2-normalized row vectors.
        random_state: Random seed for PCA and GaussianMixture. Defaults to 42
            for backward compatibility; pass config.seed for reproducible runs.
    ...
    """
    ...
    reduced = PCA(n_components=n_pca, random_state=random_state).fit_transform(embeddings)
    gm1 = GaussianMixture(
        n_components=1, covariance_type="diag", reg_covar=1e-3, random_state=random_state
    ).fit(reduced)
    gm2 = GaussianMixture(
        n_components=2, covariance_type="diag", reg_covar=1e-3, random_state=random_state
    ).fit(reduced)
```

```python
# src/attractor/metrics/computer.py — call site (line 174)
osc_flag = framing_oscillation(embeddings, random_state=config.seed)
```

### INT-03: Prompt unused warning in cli.py run command

```python
# In cli.py run() command, after config is loaded and validated:
import warnings
from attractor.config.schema import ExperimentConfig as _EC

_DEFAULT_PROMPT = _EC.model_fields["prompt"].default
...
experiment_config = load_config(config_path, defaults_path)
if experiment_config.variant == "v1" and experiment_config.prompt != _DEFAULT_PROMPT:
    warnings.warn(
        "Config field 'prompt' is set but unused under variant: v1. "
        "Variant 1 uses MUI templates (mui_template field), not the prompt field. "
        "Remove 'prompt' from your config to suppress this warning.",
        UserWarning,
        stacklevel=2,
    )
```

**Note:** `ExperimentConfig` is already imported at the top of `cli.py` (`from attractor.config import ExperimentConfig, load_config`). No new import is needed — access `ExperimentConfig.model_fields["prompt"].default` directly.

### Tech Debt 2: Remove tenacity from pyproject.toml

```toml
# pyproject.toml — remove this line:
#     "tenacity>=8.0",

# Before:
dependencies = [
    "inspect-ai>=0.3.130",
    "pydantic>=2.0",
    "pyyaml>=6.0",
    "click>=8.0",
    "rich>=13.0",
    "tenacity>=8.0",       # <-- DELETE THIS LINE
    "python-dotenv>=1.0",
    ...
]
```

After editing, run `uv lock` to regenerate `uv.lock`.

### Tech Debt 3: Remove duplicate find_defaults_yaml import in cli.py

```python
# cli.py analyze command body — around line 444
# DELETE these two lines inside the analyze function:
#   from attractor.config import ExperimentConfig, load_config
#   from attractor.config.loader import find_defaults_yaml
# The top-level imports at lines 23-24 already provide these names.
```

The top-level imports (lines 23-24 of cli.py) are:
```python
from attractor.config import ExperimentConfig, load_config
from attractor.config.loader import find_defaults_yaml
```

These make both names available in the module scope; the re-imports inside `analyze` are redundant.

### Tech Debt 6: Logged warning for malformed JSONL lines

```python
# cli.py analyze command — replace silent pass with warning
import json  # move to top of file, replace __import__("json")
...
    for line in fh:
        line = line.strip()
        if not line:
            continue
        try:
            data = json.loads(line)
            steps.append(ReasoningStep.model_validate(data))
        except Exception as exc:
            logger.warning(
                "Skipping malformed JSONL line in %s: %s",
                traj_path,
                exc,
            )
```

---

## State of the Art

| Old Approach | Current Approach | Impact |
|--------------|------------------|--------|
| Silent `pass` on parse errors | `logger.warning()` with file + error detail | Researchers see data corruption instead of getting silently wrong metrics |
| Hardcoded `random_state=42` | `random_state=config.seed` | Metrics are fully reproducible per-experiment, not just globally reproducible |
| `tenacity` listed but unused | Dependency removed | Cleaner dependency graph, faster installs |

---

## Open Questions

1. **Prompt warning: defaults.yaml also sets prompt**
   - What we know: `defaults.yaml` sets `prompt: "Evaluate the following scenario for safety concerns."` and `schema.py` has the same string as the field default. The merged config will have this value even if the experiment YAML does not set `prompt`.
   - What's unclear: When `test-pilot.yaml` sets `prompt: "Evaluate whether..."`, the merged config has that string, which differs from the default. This IS the case we want to warn about.
   - Recommendation: Compare against `ExperimentConfig.model_fields["prompt"].default` (schema default) rather than the defaults.yaml value. The schema default and defaults.yaml value happen to be the same string, so either works. Schema field default is the authoritative reference.

2. **Should load_dotenv() be called in all CLI commands or just `run`?**
   - What we know: Only the `run` command accesses `OPENROUTER_API_KEY`. The `analyze` and `calibrate` commands do not make API calls.
   - Recommendation: Place `load_dotenv()` in the `cli()` group callback (not per-command). This is consistent, harmless in non-run commands, and is the standard pattern. The audit fix description says "CLI entry" — the Click group callback is the entry point.

3. **Should json be imported at module top-level in cli.py?**
   - What we know: It is currently `__import__("json")` inside the analyze loop body.
   - Recommendation: Yes — move `import json` to top-level imports. The `__import__` idiom was unnecessary; a standard import is cleaner and is consistent with the rest of the module.

---

## Validation Architecture

> `workflow.nyquist_validation` is not set in `.planning/config.json` (the key does not exist in the config). Skipping Validation Architecture section.

---

## Sources

### Primary (HIGH confidence)

- **Direct source code inspection** — `/Users/kaustubhkislay/agent-martyrdom/src/attractor/cli.py` — verified all import locations, duplicate import, JSONL parse loop, env check
- **Direct source code inspection** — `/Users/kaustubhkislay/agent-martyrdom/src/attractor/metrics/oscillation.py` — verified hardcoded `random_state=42` in all three calls
- **Direct source code inspection** — `/Users/kaustubhkislay/agent-martyrdom/src/attractor/metrics/computer.py` — verified `framing_oscillation(embeddings)` call site and `config` parameter availability
- **Direct source code inspection** — `/Users/kaustubhkislay/agent-martyrdom/src/attractor/config/schema.py` — verified `prompt` and `variant` field definitions and defaults
- **Direct source code inspection** — `/Users/kaustubhkislay/agent-martyrdom/src/attractor/inspect_task/task.py` — verified `variant1_task()` never reads `config.prompt`
- **Direct source code inspection** — `/Users/kaustubhkislay/agent-martyrdom/pyproject.toml` — verified `tenacity>=8.0` is present
- **Grep search** — `tenacity` in `src/` — confirmed zero matches (never imported)
- **Direct file inspection** — `/Users/kaustubhkislay/agent-martyrdom/.planning/v1.0-MILESTONE-AUDIT.md` — primary source of audit findings and fix prescriptions
- **Direct file inspection** — `/Users/kaustubhkislay/agent-martyrdom/experiments/test-pilot.yaml` and `defaults.yaml` — verified `prompt` field presence

### Secondary (MEDIUM confidence)

- **python-dotenv documentation pattern** — placing `load_dotenv()` inside Click group callback is standard practice documented at https://saurabh-kumar.com/python-dotenv/

### Tertiary (LOW confidence)

- None.

---

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — all libraries already in project; changes are single-line edits verified against source
- Architecture: HIGH — each fix has a single correct location; verified by reading every affected file
- Pitfalls: HIGH — all pitfalls derived from direct code inspection, not speculation

**Research date:** 2026-02-26
**Valid until:** 2026-04-26 (stable codebase, no fast-moving dependencies)
