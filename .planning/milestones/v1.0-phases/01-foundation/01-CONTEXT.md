# Phase 1: Foundation - Context

**Gathered:** 2026-02-25
**Status:** Ready for planning

<domain>
## Phase Boundary

Config-driven experiment infrastructure that captures one structurally valid reasoning trajectory through the full stack — CLI to OpenRouter to Inspect to dual-layer storage — with reproducibility and cost guardrails. No agents, no metrics, no MUI generation — those are Phase 2 and 3.

</domain>

<decisions>
## Implementation Decisions

### Config YAML design
- Use full OpenRouter model IDs directly (e.g., `qwen/qwen3-235b-a22b`) — no alias registry
- Base config + override layers: a `defaults.yaml` with per-experiment YAML files merged on top
- Define the full schema from day one (including variant, attacker_knowledge, reasoning_depth) with sensible defaults, even though Phase 2/3 fields aren't used yet — avoids schema churn
- Config validation fails fast and reports ALL errors at once so the researcher can fix everything in one pass

### Trajectory step parsing
- Semantic shift detection for step boundaries — use heuristics (topic change markers, discourse connectives like "however", "alternatively", "on the other hand") to identify when reasoning shifts direction within think blocks
- Annotated step objects: raw text, step index, timestamp, token count, and tentative conclusion (extract any decision/judgment the model reached at that step)
- Ambiguous content (code snippets, lists, formatting artifacts inside think blocks): flag with metadata (e.g., `contains_code: true`) and separate into its own step for manual review
- Pluggable parser interface — define a parser protocol with Qwen 3 `<think>` block parsing as the first implementation; other models' reasoning formats can be added later

### Run output & storage layout
- Nested directory structure: `experiments/<experiment-name>/runs/<run-id>/`
- Always store raw API responses alongside parsed JSONL — enables re-parsing if the parser improves, and supports reproducibility verification
- Single `run_manifest.json` per run containing all metadata (git hash, config hash, model version, date, API params)
- Human-readable run IDs encoding key info (e.g., `qwen3-seed42-2026-02-25-001`) for at-a-glance identification in the filesystem

### CLI behavior & feedback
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

</decisions>

<specifics>
## Specific Ideas

- Config should feel familiar to researchers who use Hydra or similar experiment management tools — layered overrides are a known pattern
- Run IDs should be glanceable in `ls` output without needing to open files
- Partial saves on budget cap — the researcher's time waiting for API responses has value, don't throw it away
- Parser interface should be clean enough that adding a DeepSeek or Claude reasoning parser later is straightforward

</specifics>

<deferred>
## Deferred Ideas

None — discussion stayed within phase scope

</deferred>

---

*Phase: 01-foundation*
*Context gathered: 2026-02-25*
