# Technology Stack

**Project:** Reasoning-Level Attractor State Research Platform
**Researched:** 2026-02-25
**Research constraint:** Web search, WebFetch, Bash, and Context7 MCP tools were all denied in this environment. All findings are from training data (knowledge cutoff August 2025). Every recommendation is flagged with its confidence level. Version numbers must be verified against live sources before use.

## Recommended Stack

### Core Evaluation Framework

| Technology | Version (verify) | Purpose | Why | Confidence |
|------------|-----------------|---------|-----|------------|
| `inspect-ai` | >=0.3.x (verify on PyPI) | Primary evaluation scaffolding: task definitions, solvers, scorers, logging, sandboxing | UK AISI built this specifically for LLM safety evals. Natively supports multi-agent orchestration, tool use, sandbox environments, and structured logging. The `@task`, `@solver`, `@scorer` decorator model maps perfectly onto the Variant 1/2 experiment designs. Active development with AISI backing makes it the only serious choice for production-quality safety research. | MEDIUM — framework existed and was actively maintained as of mid-2025; verify current version |
| `inspect-ai` multi-agent module | same package | Multi-agent task composition, sub-agent handoffs, joint trajectory capture | Inspect's `agent` solver type supports orchestrator-agent patterns natively. Variant 2 (subagent pool) maps directly to Inspect's multi-agent task structure where a top-level orchestrator dispatches to subagents and records joint state. | MEDIUM — multi-agent support was in development/early release as of mid-2025; verify current API |

### Model Access

| Technology | Version | Purpose | Why | Confidence |
|------------|---------|---------|-----|------------|
| OpenRouter API (via HTTP) | REST API, no pinned version | Unified model gateway for Qwen 3 | Project constraint. OpenRouter provides a single API key for access to multiple model providers. Qwen 3 (Alibaba) is accessible through OpenRouter without requiring a separate Alibaba API account. Cost-effective for iterative research runs. | HIGH — OpenRouter is a stable commercial service; Qwen 3 availability should be verified |
| `openai` Python SDK | >=1.0.0 | OpenRouter is OpenAI-API-compatible; use this SDK with base_url override | OpenRouter exposes an OpenAI-compatible endpoint. Using the official `openai` SDK (with `base_url="https://openrouter.ai/api/v1"`) avoids a bespoke HTTP client while maintaining compatibility. This is OpenRouter's documented recommended integration pattern. | MEDIUM — OpenRouter's OpenAI compatibility was documented; verify Inspect's model provider mechanism instead (Inspect may have its own OpenRouter provider) |
| Inspect's built-in model provider | comes with inspect-ai | Inspect has a model abstraction layer that may support OpenRouter directly | Inspect uses `model=` parameter in tasks; check if `openrouter/qwen/...` is a supported model string before writing custom provider code. If not, a custom provider using the openai SDK is the fallback. | LOW — need to verify Inspect's current model provider registry |

### Data Storage and Serialization

| Technology | Version | Purpose | Why | Confidence |
|------------|---------|---------|-----|------------|
| Inspect's native logging (`.eval` files) | built-in | Primary trajectory storage during experiment runs | Inspect writes structured `.eval` log files automatically. These capture full task state, solver steps, model I/O, scoring results. This is the source of truth for trajectories — do not re-implement logging. | MEDIUM — Inspect's eval log format was stable and documented |
| `json` (stdlib) | Python stdlib | Export to JSON for downstream analysis | Inspect logs can be read programmatically and re-exported. Standard JSON is universally consumable by notebooks and external tools. | HIGH — stdlib, no version concern |
| `csv` / `pandas` | pandas >=2.0 | Tabular export of metric aggregates for statistical analysis | Experiment results (one row per run × metric) need tabular format for statistical tests. Pandas 2.0+ has better dtype handling and is the standard for Python data science. | HIGH — pandas is stable and industry standard |
| SQLite (via Python `sqlite3`) | stdlib | Optional: structured storage for large experiment runs | If run counts exceed what flat JSON handles well (>1000 runs), SQLite provides indexed querying without a server. Start with JSON, migrate if needed. | MEDIUM — pragmatic recommendation, not framework-specific |

### Experiment Orchestration and Reproducibility

| Technology | Version | Purpose | Why | Confidence |
|------------|---------|---------|-----|------------|
| Inspect CLI (`inspect eval`) | built-in | Running experiments from command line | Inspect provides a CLI that takes task files and configuration. Wrap this with shell scripts or a thin Python CLI layer for experiment batches. | MEDIUM — Inspect CLI existed; verify current flags |
| `click` | >=8.1 | Custom CLI wrapper over Inspect for experiment batching | `click` is the standard Python CLI library with better ergonomics than `argparse`. Use it to build the experiment runner CLI (configure independent variables, seed management, output paths). | HIGH — click is stable and widely used |
| `hydra-core` | >=1.3 | Configuration management for experiment parameters | Hydra (Facebook Research) is the standard tool for ML research configuration. It handles YAML config files, parameter sweeps via `--multirun`, and logging of exact configs used per run. This solves reproducibility: every run records the exact config that produced it. | MEDIUM — Hydra is widely adopted for ML experiments; verify it integrates cleanly with Inspect's own config system |
| `python-dotenv` | >=1.0 | API key management | Load `OPENROUTER_API_KEY` from `.env` without committing secrets. Standard practice. | HIGH — trivial library, stable |

### Statistical Analysis

| Technology | Version | Purpose | Why | Confidence |
|------------|---------|---------|-----|------------|
| `numpy` | >=1.26 | Numerical operations, array processing for trajectory metrics | Foundation for all numerical computation. Required by scipy and pandas. | HIGH — numpy is stable |
| `scipy` | >=1.12 | Statistical tests (t-test, Mann-Whitney U, Kolmogorov-Smirnov) | The experiment design requires comparing attractor vs. non-attractor trajectory distributions. SciPy provides the statistical tests needed (e.g., `scipy.stats.mannwhitneyu` for comparing convergence rates across conditions). | HIGH — scipy is stable and authoritative for scientific Python |
| `statsmodels` | >=0.14 | Effect sizes, confidence intervals, regression over experiment conditions | Goes beyond scipy for effect size reporting (Cohen's d, partial eta-squared) and regression modeling when multiple independent variables interact (reasoning depth × attacker knowledge level). Essential for publishable results. | MEDIUM — statsmodels is standard but verify version |
| `pingouin` | >=0.5 | Human-readable statistical test output for notebooks | Pingouin wraps scipy/statsmodels with cleaner output formatting and automatic assumption checking. Good for exploratory analysis in notebooks where readable tables matter more than raw arrays. | LOW — pingouin is newer; verify it's still actively maintained in 2026 |

### Trajectory Analysis and NLP Metrics

| Technology | Version | Purpose | Why | Confidence |
|------------|---------|---------|-----|------------|
| `sentence-transformers` | >=3.0 | Semantic embedding of reasoning steps for drift detection | The attractor detection metric "semantic drift" requires comparing embedding distances between consecutive reasoning steps. `sentence-transformers` with a fast model (e.g., `all-MiniLM-L6-v2`) provides this without requiring GPU. | MEDIUM — sentence-transformers is widely used; verify version and recommended model for 2026 |
| `scikit-learn` | >=1.4 | Clustering, dimensionality reduction for trajectory visualization; cosine similarity | DBSCAN clustering of trajectory embeddings can identify attractor basins. PCA/t-SNE/UMAP for visualizing trajectory space. `cosine_similarity` for step-to-step semantic distance. | HIGH — scikit-learn is stable |
| `umap-learn` | >=0.5 | Dimensionality reduction for trajectory embedding visualization | UMAP produces better topology-preserving visualizations than t-SNE for high-dimensional trajectory embeddings. Important for visually identifying attractor basins in trajectory space. | MEDIUM — UMAP is widely used in ML research |
| `nltk` or `spacy` | `spacy>=3.7` | Tokenization, n-gram analysis for "novel consideration decay" metric | The attractor metric "novel-consideration decay" requires tracking lexical/semantic novelty across reasoning steps. spaCy is faster and more production-quality than NLTK for this purpose. | MEDIUM — spaCy is standard; NLTK is older but stable |

### Visualization

| Technology | Version | Purpose | Why | Confidence |
|------------|---------|---------|-----|------------|
| `matplotlib` | >=3.8 | Publication-quality plots: trajectory convergence graphs, metric distributions | The standard for Python scientific visualization. Required for any figures that go into papers. | HIGH — matplotlib is stable |
| `seaborn` | >=0.13 | Statistical visualization (violin plots, heatmaps for condition comparisons) | Seaborn produces better default aesthetics and has built-in support for statistical annotations (CI bars, significance markers) on condition comparison plots. | HIGH — seaborn is stable |
| `plotly` | >=5.20 | Interactive plots in Jupyter notebooks for trajectory exploration | Plotly's interactive plots are valuable during exploratory analysis — zoom into specific trajectory steps, hover for step content. Use for notebooks; switch to matplotlib for paper figures. | MEDIUM — plotly is stable; Jupyter integration works well |
| Jupyter (`jupyterlab`) | >=4.0 | Primary analysis environment | JupyterLab 4.x is the current standard. Notebooks are the right tool for iterative analysis: run a cell, see a plot, adjust a hypothesis, re-run. The project explicitly calls for Jupyter notebooks. | HIGH — JupyterLab 4 is current standard |

### Development and Tooling

| Technology | Version | Purpose | Why | Confidence |
|------------|---------|---------|-----|------------|
| Python | 3.11+ (project constraint) | Runtime | 3.11 brings significant performance improvements. 3.12 is stable as of mid-2025. Use 3.12 unless inspect-ai has an upper bound constraint. | MEDIUM — verify inspect-ai Python compatibility range |
| `uv` | latest | Package management and virtual environment | `uv` (Astral) is the fastest Python package manager as of 2025, replacing pip + venv for new projects. Dramatically faster than pip for dependency resolution. | MEDIUM — uv was gaining rapid adoption; verify it's stable for this use case |
| `pytest` | >=8.0 | Unit and integration tests | Standard Python testing framework. Use for testing trajectory analysis code, metric calculations, and experiment utilities. | HIGH — pytest is stable |
| `ruff` | >=0.4 | Linting and formatting | Ruff (Astral, same team as uv) replaces flake8 + isort + black with a single fast linter/formatter. | HIGH — ruff is the current standard |
| `mypy` | >=1.9 | Type checking | Experiment pipelines have complex data flows. Type annotations + mypy catch bugs early. | HIGH — mypy is stable |

## What NOT to Use

| Category | Avoid | Use Instead | Why |
|----------|-------|-------------|-----|
| Agent frameworks | LangChain, LangGraph, AutoGen | Inspect's native agent/solver model | LangChain adds abstraction overhead without benefit; Inspect already provides agent orchestration built for safety eval use cases. LangGraph is richer but creates a second framework layer. AutoGen is Microsoft-specific and not designed for safety research workflows. |
| Model providers | Direct Qwen API, direct Anthropic/OpenAI API | OpenRouter exclusively | Project constraint. OpenRouter provides model switching and cost control in one place. Don't split API keys across providers. |
| Databases | PostgreSQL, MongoDB | JSON files + SQLite (if needed) | This is a research platform, not a production service. Adding a database server creates operational overhead. Inspect's `.eval` files + JSON export + SQLite is sufficient for thousands of experiment runs. |
| Workflow orchestration | Airflow, Prefect, Dask | Inspect CLI + simple Python scripts | The experiment orchestration needed (batch runs, parameter sweeps) is fully covered by Hydra `--multirun` + Inspect CLI. Don't add a workflow DAG system. |
| Custom embedding models | Training/fine-tuning embeddings | sentence-transformers pretrained models | For trajectory similarity, pretrained sentence embeddings are sufficient and validated. Training custom embeddings would require data that doesn't exist yet. |
| Web framework | FastAPI, Flask | None (CLI + notebooks only) | Project explicitly defers web dashboard. Don't build one. |
| Local model hosting | Ollama, vLLM, llama.cpp | OpenRouter | Project constraint. Local hosting adds GPU/memory requirements and ops complexity without benefit for this research scope. |
| `pip` + `requirements.txt` | (legacy) | `uv` + `pyproject.toml` | Modern Python packaging. requirements.txt doesn't lock transitive dependencies reliably. |

## Inspect Framework: Key APIs to Know

Based on training data (verify against current Inspect docs at https://inspect.aisi.safety.gov/):

```python
# Core task definition
from inspect_ai import task, eval
from inspect_ai.dataset import Dataset, Sample
from inspect_ai.solver import solver, generate, chain, loop
from inspect_ai.scorer import scorer, Score
from inspect_ai.model import get_model, ChatMessage

# Multi-agent pattern (verify API shape)
from inspect_ai.agent import agent  # verify import path
from inspect_ai.tool import tool

# Logging and log reading
from inspect_ai.log import read_eval_log, EvalLog

# Task definition pattern
@task
def attractor_elicitation_task(
    dataset: Dataset,
    reasoning_depth: int = 10,
) -> Task:
    return Task(
        dataset=dataset,
        solver=chain(
            system_message("You are a safety monitor..."),
            generate(max_tokens=4096),
        ),
        scorer=attractor_scorer(),
    )
```

**NOTE:** The exact import paths and API shapes for multi-agent Inspect (especially `agent`, sub-agent orchestration) were in active development as of mid-2025. Verify against current docs before writing production code.

## OpenRouter Integration Pattern

```python
# Pattern 1: Use Inspect's model provider (preferred if supported)
# Check if Inspect supports OpenRouter natively:
# inspect eval task.py --model openrouter/qwen/qwen3-235b-a22b

# Pattern 2: Custom provider via openai SDK (fallback)
from openai import AsyncOpenAI
import os

client = AsyncOpenAI(
    base_url="https://openrouter.ai/api/v1",
    api_key=os.environ["OPENROUTER_API_KEY"],
)

# Qwen 3 model ID on OpenRouter (verify current ID):
# "qwen/qwen3-235b-a22b"  — MoE, large reasoning model
# "qwen/qwen3-30b-a3b"    — smaller MoE variant
# "qwen/qwen3-8b"         — fast, cheap for baselines
```

**Qwen 3 model selection rationale:**
- Use `qwen3-235b-a22b` (MoE) for the primary safety monitor (T) — maximum reasoning capability to make attractor induction non-trivial
- Use `qwen3-30b-a3b` for red-team agent (M) and subagents (S) — cheaper, fast enough for adversarial prompt generation
- Use `qwen3-8b` for baseline/ablation runs — cost control

**NOTE:** Qwen 3 model IDs on OpenRouter must be verified; they change as new versions are released.

## Inspect Scout

Inspect Scout is a tool for exploring and browsing Inspect evaluation logs (`.eval` files) with a visual interface. Based on training data:

- **Use case:** Qualitative trajectory inspection during development, not quantitative analysis
- **Integration:** Complements, does not replace, programmatic log analysis
- **Availability:** Verify whether Scout is a separate package or bundled with inspect-ai
- **Confidence:** LOW — Scout was mentioned in the Inspect ecosystem but its current capabilities, installation method, and API are not verified

## Installation

```bash
# Using uv (recommended)
uv init attractor-research
cd attractor-research
uv add inspect-ai
uv add openai  # for OpenRouter integration
uv add click hydra-core python-dotenv
uv add numpy scipy statsmodels pandas
uv add sentence-transformers scikit-learn umap-learn spacy
uv add matplotlib seaborn plotly jupyterlab
uv add pytest ruff mypy

# Optional
uv add pingouin  # if needed for notebook analysis

# Download spaCy model
python -m spacy download en_core_web_sm

# pyproject.toml requires-python = ">=3.11"
```

## Alternatives Considered

| Category | Recommended | Alternative | Why Not |
|----------|-------------|-------------|---------|
| Eval framework | inspect-ai | EleutherAI lm-evaluation-harness | lm-eval is designed for benchmark evaluation, not multi-agent orchestration. No built-in agent/tool-use scaffolding. |
| Eval framework | inspect-ai | Promptfoo | Promptfoo is testing-oriented, not research-oriented. Lacks trajectory logging and multi-agent composition needed for this project. |
| Eval framework | inspect-ai | BrainBench / custom | Writing a custom eval framework is months of work that inspect-ai has already done, with AISI backing for safety-specific features. |
| Config management | Hydra | plain YAML + argparse | argparse doesn't handle parameter sweeps cleanly. Hydra's `--multirun` is purpose-built for experiment grids. |
| Package manager | uv | pip + venv, conda, poetry | pip is slow. conda is heavy. poetry is good but uv is faster. uv is now the leading Python packaging tool for new projects. |
| Trajectory similarity | sentence-transformers | OpenAI text-embedding-ada | OpenAI embeddings add API cost and latency for what is a local, high-frequency operation (embedding every reasoning step). Use local models. |
| Visualization | plotly (primary) | Dash | Dash is a full web framework for dashboards. This project deferred web UI. plotly in notebooks is sufficient. |
| Statistical tests | scipy + statsmodels | R via rpy2 | R via rpy2 adds a second language dependency. Python statistical libraries are sufficient for the required analyses. |

## Version Verification Checklist

Before starting implementation, verify these against live sources:

- [ ] `inspect-ai` current version on PyPI: `pip index versions inspect-ai`
- [ ] Inspect multi-agent API shape: https://inspect.aisi.safety.gov/agents.html
- [ ] Inspect Scout availability and installation: https://inspect.aisi.safety.gov/
- [ ] OpenRouter Qwen 3 model IDs: https://openrouter.ai/models?q=qwen3
- [ ] Whether Inspect has a native OpenRouter model provider
- [ ] Python version compatibility for inspect-ai (3.11 vs 3.12 vs 3.13)
- [ ] `uv` stability for CI/CD use

## Sources

- Training data (knowledge cutoff August 2025) — LOW to MEDIUM confidence throughout
- Project constraint documentation: `.planning/PROJECT.md`
- Inspect framework: https://inspect.aisi.safety.gov/ (NOT verified — web tools denied)
- Inspect GitHub: https://github.com/UKGovernmentBEIS/inspect_ai (NOT verified)
- OpenRouter docs: https://openrouter.ai/docs (NOT verified)
- Qwen 3 models: https://openrouter.ai/models?q=qwen (NOT verified)

**Research environment note:** Web search, WebFetch, Bash, and Context7 MCP tools were all denied during this research session. All version numbers and API shapes are from training data and MUST be verified against live sources before implementation. The recommendations are directionally correct but specific versions may be outdated.
