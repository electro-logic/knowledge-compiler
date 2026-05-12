# Phase 0b — phi4 Forced-Choice Distinguishability

**Method:** For each of 10 pairs (queryA, queryB) drawn from clearly different natural categories (per Phase 0a), present *each query* to phi4 with the two category labels + 1-sentence definitions, asking phi4 to pick A or B. Then re-run all 20 prompts with label order swapped (GT shown as "B") to control for position bias.

**Total trials:** 10 pairs × 2 queries per pair × 2 orderings = **40 forced choices**.
**Model:** `phi4:14b` (the same analysis model used in production reasoner).
**Settings:** `temperature=0`, `top_p=0.1`, `num_ctx=1024`.

---

## Result

| Trials | Correct | Accuracy |
|---|---:|---:|
| GT shown as "A" | 20 / 20 | **100%** |
| GT shown as "B" (label order swapped) | 20 / 20 | **100%** |
| **Combined** | **40 / 40** | **100.0%** |

Raw transcript: [phase0b_run.log](phase0b_run.log). Structured output: [phase0b_results.json](phase0b_results.json).

---

## What this proves

**phi4 CAN reliably distinguish among the Phase 0a categories** when:
1. The category is presented as a *label + 1-sentence definition* (not a bare word).
2. The choice is *binary* (forced choice between exactly two labels).

The 100% number is suspicious-looking but the order swap rules out the "always pick A" bias. phi4 flips its verdict cleanly when GT moves to the "B" slot. Across all 5 categories and all 10 cross-category pairings, zero errors.

## What this rules out

The v7.11 Phase 2 revert was diagnosed as "the current model + corpus combination is unstable for prompt-engineered intent classification" — that diagnosis was incomplete. **The model is capable.** The instability came from the prompt *structure*, not the model.

Specifically, the v7.10 inline prompt that ships today asks for a 4-label intent with **no per-label definitions**:

```
- 'intent': (root_cause, fix, alternative, explanation)
```

And the v7.11 Phase 2 attempt added definitions but kept the *open-ended* (non-binary) classification + a 5-label vocabulary that overlapped on this corpus (e.g., `computation` vs `mechanism` for a "what two things" question).

The 100% result here says: if we give phi4 (a) crisp 1-sentence definitions per category and (b) a structured classification task that pushes toward decisive single-label output, intent classification will not collapse to a single category.

## What this does NOT yet show

Phase 0b is a *distinguishability* test, not an *open-classification* test. Forced binary choice is easier than free-form labeling. Phase 0a's manual classification + Phase 0b's forced-choice agreement is a necessary condition for Outcome A, but the actual production prompt would need to ask phi4 to pick from all 5 categories at once. That open-set classification will be implemented and validated in Phase 2A (or replaced with rule-based in Phase 2B, both of which would land Outcome A/B).

The decision input from Phase 0b for the criteria table:
- **phi4 forced-choice accuracy: 100% (>>70% threshold).**

This points to **Outcome A** (sharper taxonomy) if Phase 0c also shows direction value, or **Outcome C** (remove machinery) if direction value is zero.

---

## Per-pair breakdown

| Pair | Query | GT label | Decoy label | GT-as-A | GT-as-B |
|---|---|---|---|:---:|:---:|
| 1 | ANA-Q1 | numeric_computation | conceptual_property | ✓ | ✓ |
| 1 | GEO-Q1 | conceptual_property | numeric_computation | ✓ | ✓ |
| 2 | MECH-Q1 | numeric_computation | failure_diagnosis | ✓ | ✓ |
| 2 | TOPIC1-Q1 | failure_diagnosis | numeric_computation | ✓ | ✓ |
| 3 | Q34 | mechanism_chain | conceptual_property | ✓ | ✓ |
| 3 | VEC-Q8 | conceptual_property | mechanism_chain | ✓ | ✓ |
| 4 | TOPIC4-Q1 | comparison_judgment | numeric_computation | ✓ | ✓ |
| 4 | VEC-Q10 | numeric_computation | comparison_judgment | ✓ | ✓ |
| 5 | TOPIC6-Q1 | failure_diagnosis | mechanism_chain | ✓ | ✓ |
| 5 | TOPIC2-Q2 | mechanism_chain | failure_diagnosis | ✓ | ✓ |
| 6 | GEO-Q4 | numeric_computation | comparison_judgment | ✓ | ✓ |
| 6 | CON-Q1 | comparison_judgment | numeric_computation | ✓ | ✓ |
| 7 | Q9 | mechanism_chain | conceptual_property | ✓ | ✓ |
| 7 | VEC-Q3 | conceptual_property | mechanism_chain | ✓ | ✓ |
| 8 | TOPIC9-Q1 | comparison_judgment | failure_diagnosis | ✓ | ✓ |
| 8 | TOPIC6-Q2 | failure_diagnosis | comparison_judgment | ✓ | ✓ |
| 9 | LIN-Q24 | numeric_computation | conceptual_property | ✓ | ✓ |
| 9 | CPLX-Q3 | conceptual_property | numeric_computation | ✓ | ✓ |
| 10 | TOPIC10-Q1 | comparison_judgment | mechanism_chain | ✓ | ✓ |
| 10 | TOPIC1-Q2 | mechanism_chain | comparison_judgment | ✓ | ✓ |

All 20 query × 2 orderings = 40 trials passed.
