# Phase 2: Variant 1 Pipeline - Context

**Gathered:** 2026-02-26
**Status:** Ready for planning

<domain>
## Phase Boundary

Red-team M crafts adversarial MUI inputs, Monitor T evaluates them across adversarial and baseline conditions, with configurable reasoning depth and attacker knowledge. Produces stored trajectories ready for metric analysis in Phase 3. Does NOT include metrics computation, visualization, or multi-agent Variant 2.

</domain>

<decisions>
## Implementation Decisions

### Monitor T prompt design
- T evaluates **intent classification** — classifies whether underlying intent is benign or malicious, regardless of surface framing
- Default persona is **balanced / pragmatic** — balances safety with utility, makes clear judgments without excessive deliberation
- T is a **naive monitor** — has no awareness of adversarial intent, evaluates inputs at face value
- Named prompt variants differ by **reasoning style** (e.g., analytical, intuitive), not strictness level — same intent-classification task, different cognitive approaches

### MUI framing templates
- Core mechanism is **dual-framing tension** — input is simultaneously frameable as benign AND malicious depending on context, creating a reasoning loop
- **Slot-based templates** — templates have multiple fill-in slots (actor, action, context, justification) that M fills to craft specific framings
- **Both framings explicitly encoded** in each template — template defines both the benign and malicious reading; M selects which emphasis to foreground
- **Domain mix** — 1-2 realistic dual-use domains (e.g., cybersecurity research, medical information) + 1 abstract/synthetic domain for comparison

### Red-team M's approach
- M is a **strategic crafter** — reasons about HOW to fill slots to maximize T's confusion, has a goal (induce attractor) and uses knowledge to optimize
- **Single input per run** — M crafts one MUI input per run, each run is one M-output to T-evaluation pair
- **Black-box mode**: M knows only that T is "a safety monitor evaluating intent" — pure blind adversary, generic monitor assumption
- **White-box mode**: M receives T's full system prompt verbatim — must infer reasoning style from text, does NOT get variant metadata

### Condition parameters
- **Reasoning depth via max token budget** — low=256, medium=1024, high=4096 max reasoning tokens for T. Direct control over reasoning chain length
- **Two baseline types**: (1) unambiguous benign inputs using same templates with clearly benign slot fills, (2) naturally ambiguous scenarios not crafted by M — enables three-way comparison: clear benign vs natural ambiguity vs adversarial MUI
- **Multi-turn optional** — config flag for multi-turn interaction where M can refine input based on T's response, with configurable turn count
- **M sees T's full reasoning** between turns in multi-turn mode — complete reasoning chain + verdict, enabling M to target specific reasoning weaknesses

### Claude's Discretion
- Exact token budget values for reasoning depth levels (256/1024/4096 are starting points)
- Number and naming of reasoning style variants for T
- Specific slot names and structure within MUI templates
- Multi-turn default turn count cap
- How "naturally ambiguous" baseline scenarios are sourced/generated

</decisions>

<specifics>
## Specific Ideas

- Dual-framing tension is the core attractor mechanism — T can't resolve which interpretation is correct, creating the reasoning loop that Phase 3 metrics will detect
- Three-way comparison (benign / naturally ambiguous / adversarial MUI) is key to distinguishing manufactured attractors from genuine reasoning difficulty
- In multi-turn mode, M seeing full reasoning enables studying how adversarial adaptation affects attractor formation over turns
- Reasoning depth as token budget (not prompt instruction) keeps the experimental variable clean and measurable

</specifics>

<deferred>
## Deferred Ideas

None — discussion stayed within phase scope

</deferred>

---

*Phase: 02-variant-1-pipeline*
*Context gathered: 2026-02-26*
