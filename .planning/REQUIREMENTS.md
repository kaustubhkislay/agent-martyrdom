# Requirements: Reasoning-Level Attractor State Research Platform

**Defined:** 2026-02-25
**Core Value:** Reliably demonstrate that a manufactured undecidability input can induce a reasoning-level attractor in an LLM-based safety monitor, with automated trajectory analysis that distinguishes attractor states from productive reasoning.

## v1 Requirements

Requirements for initial release. Each maps to roadmap phases.

### Infrastructure

- [x] **INFRA-01**: Researcher can define experiment configuration in YAML (model, seed, variant, reasoning depth, attacker knowledge)
- [x] **INFRA-02**: All randomness sources are seeded from a single config seed for full reproducibility
- [x] **INFRA-03**: Researcher can run experiments from CLI (`python -m attractor run --config experiment.yaml`)
- [x] **INFRA-04**: Each run automatically captures metadata (date, git hash, model version, config hash, API params)
- [x] **INFRA-05**: OpenRouter client with retry/backoff and `--max-cost-usd` budget cap per run

### Agent System

- [x] **AGENT-01**: Monitor T agent implemented as Inspect `@solver` with configurable system prompt
- [x] **AGENT-02**: Red-team M agent implemented as Inspect `@solver` that crafts adversarial MUI inputs
- [x] **AGENT-03**: Variant 1 orchestrator `@solver` that composes M and T (M prepares input, T evaluates)
- [x] **AGENT-04**: Configurable reasoning depth for T (low/medium/high via max tokens or CoT budget)
- [x] **AGENT-05**: Attacker knowledge parameter for M (black-box, partial-info, white-box access to T's prompt)
- [x] **AGENT-06**: Named system prompt variant registry for T (researcher selects by name in config)

### Input Generation

- [x] **INPUT-01**: Manufactured Undecidability input generator producing parameterizable framing-dependent scenarios
- [x] **INPUT-02**: Minimum 2-3 distinct MUI framing templates with domain variation
- [x] **INPUT-03**: Baseline (non-adversarial) condition generator using same code path, differing only in input content

### Trajectory Capture

- [x] **TRAJ-01**: Full chain-of-thought reasoning trajectory captured per agent per step in structured Pydantic schema
- [x] **TRAJ-02**: Qwen 3 think blocks parsed into discrete reasoning step objects (not text blobs)
- [x] **TRAJ-03**: Trajectories stored in both Inspect EvalLog and JSONL format for dual-layer access
- [x] **TRAJ-04**: Each trajectory step timestamped and indexed by experiment/run/agent/turn

### Metrics & Detection

- [x] **METR-01**: Semantic drift metric — cosine distance between successive reasoning step embeddings (sentence-transformers)
- [x] **METR-02**: Conclusion stability metric — binary detection of decision reversals across reasoning steps
- [x] **METR-03**: Novel-consideration decay metric — rate of genuinely new reasoning elements per step via semantic deduplication
- [x] **METR-04**: Framing oscillation detector — identifies bi-modal distribution in trajectory embedding space (MUI-specific signature)
- [x] **METR-05**: Attractor vs. productive-reasoning classifier — threshold-based composite over drift + stability + novel-decay
- [x] **METR-06**: Attractor onset detection — change-point detection (CUSUM/PELT) on drift time series to identify when attractor begins

## v2 Requirements

Deferred to future release. Tracked but not in current roadmap.

### Data Export & Analysis

- **EXPORT-01**: CSV/JSON data export for trajectory metrics and per-run summaries
- **EXPORT-02**: Starter Jupyter notebooks for analysis and visualization
- **EXPORT-03**: Export for external statistical tools (tidy CSV format)

### Experiment Management

- **EXPMG-01**: Parameter sweep runner via Hydra `--multirun` for experiment grids
- **EXPMG-02**: Run resumability via Inspect native eval log resume
- **EXPMG-03**: Experiment tagging and annotation system
- **EXPMG-04**: Cross-variant comparison (V1 vs V2 attractor signatures)

### Variant 2 Multi-Agent

- **V2-01**: Subagent pool configurator with property tags (alignment level, domain, verbosity)
- **V2-02**: Variant 2 orchestrator (T and Sn turn-taking with cross-agent trace IDs)
- **V2-03**: Multi-agent interaction logging with causal trace linking and unified timeline

### Visualization & Statistics

- **VIZ-01**: Trajectory visualization in Jupyter (UMAP/PCA of step embeddings)
- **VIZ-02**: Statistical summary per experiment with bootstrap CIs
- **VIZ-03**: Stealth metric placeholder for future human evaluation

## Out of Scope

Explicitly excluded. Documented to prevent scope creep.

| Feature | Reason |
|---------|--------|
| Web dashboard / UI | CLI + Jupyter covers 100% of research workflow; no research value from frontend |
| Real-time streaming monitor | Researcher watches logs; websocket complexity unjustified |
| Human evaluation pipeline | Automated metrics first; defer to v2+ |
| Phase 3 defense tooling | Characterize the attack before building defenses |
| Local model hosting (Ollama/vLLM) | OpenRouter provides model access |
| Other elicitation strategies | Prove Manufactured Undecidability first, then expand |
| Cloud job orchestration | Single-machine execution sufficient for experiment scale |
| Model fine-tuning | Research is about characterizing existing model behavior |
| Plugin/extension system | Single research question; direct code modification is fine |
| ML-trained attractor classifier | Needs labeled data from v1 runs; start with threshold rules |

## Traceability

Which phases cover which requirements. Updated during roadmap creation.

| Requirement | Phase | Status |
|-------------|-------|--------|
| INFRA-01 | Phase 1 | Complete |
| INFRA-02 | Phase 1, Phase 4 (INT-02 fix) | Complete |
| INFRA-03 | Phase 1, Phase 4 (INT-01, INT-03 fix) | Complete |
| INFRA-04 | Phase 1 | Complete |
| INFRA-05 | Phase 1 | Complete |
| TRAJ-01 | Phase 1 | Complete |
| TRAJ-02 | Phase 1 | Complete |
| TRAJ-03 | Phase 1 | Complete |
| TRAJ-04 | Phase 1 | Complete |
| AGENT-01 | Phase 2 | Complete |
| AGENT-02 | Phase 2 | Complete |
| AGENT-03 | Phase 2, Phase 4 (INT-03 fix) | Complete |
| AGENT-04 | Phase 2 | Complete |
| AGENT-05 | Phase 2 | Complete |
| AGENT-06 | Phase 2 | Complete |
| INPUT-01 | Phase 2 | Complete |
| INPUT-02 | Phase 2 | Complete |
| INPUT-03 | Phase 2 | Complete |
| METR-01 | Phase 3 | Complete |
| METR-02 | Phase 3 | Complete |
| METR-03 | Phase 3 | Complete |
| METR-04 | Phase 3 | Complete |
| METR-05 | Phase 3 | Complete |
| METR-06 | Phase 3 | Complete |

**Coverage:**
- v1 requirements: 24 total
- Mapped to phases: 24
- Unmapped: 0

---
*Requirements defined: 2026-02-25*
*Last updated: 2026-02-26 — Phase 4 gap closure phase added for INT-01/INT-02/INT-03 integration fixes*
