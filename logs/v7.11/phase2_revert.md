# v7.11 Phase 2 — REVERTED

**Decision:** Phase 2 (intent classifier rewrite + MECH-Q4 rule 6c sharpening) is reverted to v7.10 state. Phase 0 + Phase 1 ship as v7.11.

## What was attempted

Two prompt-engineering passes:

**v1 (commit-prepared, never committed):**
- Rewrite `domain_prompts.json:reasoning.intent_analysis_prompt` from v7.10's 4-category vocabulary (`root_cause` / `fix` / `alternative` / `explanation`) to a 5-category vocabulary (`definition` / `mechanism` / `comparison` / `computation` / `failure_diagnosis`) with worked examples per category.
- Add `INTENT_DIRECTION` per-intent direction map in `reasoner.py`.
- Wire `_analyze_query` to load the prompt from `domain_prompts.json` (instead of the v7.10 inline hardcode).
- Sharpen rule 6c with "ABSOLUTE PROHIBITION on qualitative questions" language.

**v2 (commit-prepared, never committed):**
- Tightened the `computation` definition with explicit counter-examples ("what TWO things" → mechanism, not computation).
- Added the MECH-Q4 question verbatim as a qualitative worked example in rule 6c.

## Why reverted

| Run | Intent distribution (11 canary questions) | MECH-Q4 block |
|---|---|---|
| v7.10 baseline | 1 category (all root_cause) | emits `value: 1.0` |
| Phase 2 v1     | 2 categories (computation: 7, mechanism: 4) | emits `value: F/m` (yaml_malformed) |
| Phase 2 v2     | 1 category (all mechanism)   | emits `value: 0.85 unit: "N·s²/kg"` |

Two iterations converged in opposite directions:
- v1 over-classified numeric questions as `computation`, including the descriptively-counted MECH-Q4.
- v2 over-corrected to "default if uncertain: mechanism" and collapsed everything.

MECH-Q4's cosmetic Final Answer block persisted across all three states. Even with the question text verbatim in rule 6c as a "DO NOT emit block" worked example, the synthesis LLM still emitted one (with junk content).

## What this teaches

The current model + corpus combination is unstable for prompt-engineered intent classification at the granularity of 5 orthogonal categories. Possible deeper causes:

1. **phi4 may not be the right model for fine-grained classification.** It works well on 2-3 broad categories (its v7.10 collapse to `root_cause` is at least consistent). 5 categories with examples may exceed its instruction-following depth.
2. **Synthesis LLM (deepseek-r1) overrides rule 6c.** The rule lives in the synthesis prompt but the LLM's training data heavily biases "the answer to a numeric-looking question is a number." A worked example doesn't override that bias.
3. **The corpus genuinely lacks intent diversity.** Mechanics and analytic geometry questions are mostly "compute X" or "explain X". The four other categories (definition / comparison / failure_diagnosis) need question types this corpus doesn't have.

## Action

Reverted files (all back to v7.10 state):
- `reasoner.py:_analyze_query` — inline prompt with v7.10 4-category vocabulary
- `reasoner.py` direction selection — `direction = "both" if intent == "root_cause" else "forward"`
- `reasoner.py:_coerce_analysis` default — `"explanation"`
- `domain_prompts.json:reasoning.intent_analysis_prompt` — v7.10 single-paragraph text
- `domain_prompts.json:synthesis_instructions[5]` — rule 6c back to v7.10's "Omit this section entirely for qualitative questions..."
- The "Worked example (qualitative 'what N things'...)" block removed; v7.10's single "Worked example (qualitative — NO Final Answer block)" stays.

## v7.11 final scope (after revert)

Shipped:
- **Phase 0**: graph drift removed via cold rebuild (314/457 → 266/436).
- **Phase 1a**: SymPy-backed tiered unit comparison (`tools/_score_helpers.compare_units`).
- **Phase 1b**: 3 parser-robustness patches (YAML block regex with prose between header and fence; `°` → `degrees` Unicode; `roots` and `dimensions` dimensionless tokens). 14/14 unit tests pass.
- **Phase 1b measurement**: 32/32 numeric (unchanged from v7.10); 5/6 keyword (+1, VEC-Q21 recovered); 31/32 unit_match (+26 vs v7.10's 5/32).

Deferred to v7.12:
- Intent classifier rewrite — needs model-side investigation (try different analysis model, or accept that on this corpus the classifier is decorative).
- MECH-Q4 cosmetic block — persistent across three prompt versions; may need synthesis-side enforcement (post-processing strip) rather than prompt-side prohibition.
- Optional `gap_threshold` sweep — Phase 1b/Phase 3 numbers don't reveal a need.

## Next: Phase 3 confirm

Run a full 6-folder baseline against the reverted state to confirm Phase 0+1 is stable. Expected: identical to Phase 1b's results (32/32 num, 5/6 kw, 31/32 unit_match) because nothing changed except Phase 2 was reverted.
