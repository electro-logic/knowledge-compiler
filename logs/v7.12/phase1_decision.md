# Phase 1 — Architectural Decision

**Decision: Outcome C — Remove the intent-direction machinery.**

---

## Applying the criteria table

| Phase 0a (categories) | Phase 0b (phi4 accuracy) | Phase 0c (forward ever wins on correctness?) | → Outcome |
|---|---|---|---|
| ≥4 distinct, none dominant | >70% | Yes | A |
| ≥4 distinct, none dominant | <50% | Yes | B |
| **≥4 distinct** | **Any** | **No** | **C** ← we land here |
| 1-2 dominant categories | Any | Any | C |
| Ambiguous middle | Any | Any | PAUSE |

**My Phase 0 values:**

| Diagnostic | Value | Threshold | Verdict |
|---|---|---|---|
| Phase 0a categories | **5** distinct (numeric_computation, conceptual_property, mechanism_chain, comparison_judgment, failure_diagnosis) | ≥4 | ✅ clear |
| Phase 0a dominance | **41.5%** (numeric_computation) | <60% | ✅ clear |
| Phase 0b phi4 forced-choice accuracy | **100% (40/40)** | >70% | ✅ clear |
| Phase 0c forward wins on correctness | **0/10** | "Yes" required for A or B | ❌ no win |
| Phase 0c forward wins on edges-only | 10/10 (forward avg 115.3 vs both 233.7) | discounted per decision rule | n/a |

All four values are in the unambiguous zone. No PAUSE needed. The data lands cleanly on Outcome C.

---

## Why C and not A

A would require that direction selection (forward vs both) improves correctness for at least one category. Phase 0c shows:

- Numeric (4 queries): same 4/4 pass in either direction.
- Failure_diagnosis (Q9): wrong in both directions, for an orthogonal synthesis reason.
- Mechanism (2 queries): "both" gives longer answers but not measurably more correct on this corpus.
- Comparison (1 query): similar.
- Conceptual (2 queries): similar.

The categories ARE real and phi4 CAN distinguish them (Phase 0b proves it). But **they map to the same direction choice on this corpus**: `both` is universally fine. Phase 0c's strict-subset finding (`forward ⊂ both` for every query, in trace edges) means bidirectional walk is purely additive; the question is only whether the extra backward edges help. They don't help correctness. They double traversal cost.

If we kept the machinery and shipped Phase 0a's 5-category taxonomy, we'd be classifying queries into buckets that all behave identically on this corpus. That's exactly the "machinery for the machinery's sake" the prompt warns against.

## Why C and not B

B (different classifier — rule-based or embedding-clustered) is justified only if phi4 fails Phase 0b. phi4 passed at 100%. The classifier isn't broken; the *use* of the classifier (direction selection) is what doesn't pay rent.

## Why this is not a v7.11-redux

v7.11's Phase 2 prompt-engineering attempts diverged in opposite directions ([phase2_revert.md](../v7.11/phase2_revert.md)) and were reverted. That diagnosis blamed the model. Phase 0b proves the model is fine. v7.11's failure was that *open-set* intent classification with no per-label definitions collapses to one label, while a structured forced-choice with definitions gets 100%. v7.12 doesn't try to fix that — it removes the question entirely.

---

## What removing the machinery actually means

Outcome C scope decisions (writing these out for Phase 2):

### Definitely remove
1. **`reasoner.py:117`** — the `direction = "both" if intent == "root_cause" else "forward"` branch. v7.11's effective behavior is `"both"` always (because every query collapses to `root_cause`); v7.12 just makes that explicit by writing `direction = "both"`.
2. **`reasoner.py:_analyze_query`** — drop the `intent` field from the prompt + the `_coerce_analysis` intent normalization. Keep entity extraction and functional_role (both used elsewhere).
3. **The env-var override** (`KCQ_DIRECTION_OVERRIDE`) added during Phase 0c — was a diagnostic-only hook, gets removed with the rest.
4. **`tools/analyze_evaluation.py`** — drop the intent distribution table.

### Keep (with adjustment)
5. **`law_enforcer.py` Law 1** ("Root-cause walks may only have physics/timing rank ≤ 1 as causes") — currently fires universally because every v7.11 query is `intent="root_cause"`. To preserve this universal filtering behavior after intent is removed, the law should become **unconditional on the intent argument** (the `intent == "root_cause"` guard removed). The law as a graph-edge constraint stays.
6. **Intent field in per-question JSON output** — keep as a literal stub (`"intent": "root_cause"` or `"intent": "(removed in v7.12)"`) so downstream eval tools and historical v7.10/v7.11 JSONs are still readable side-by-side. Choose: stub it with `"removed"` and add a one-line note in the report.

### Optional
7. **`domain_prompts.json:reasoning.intent_analysis_prompt`** — if it exists (need to verify), it can be removed. The v7.10/v7.11 reasoner uses an inline prompt anyway; the domain_prompts.json variant was added in v7.11 Phase 2 and reverted with the rest of Phase 2.

---

## Risk: what if Phase 3 baseline regresses?

The acceptance criterion for Outcome C is:
> Numeric 32/32 unchanged; edges/query unchanged from v7.11; codebase is cleaner.

v7.11's edges/query average across 82 queries was ~230 (math folders) / ~70 (FPGA folder). Outcome C's `direction="both"` everywhere should match this exactly because v7.11 already does `direction="both"` for every query (intent always collapses to root_cause).

The only mechanism by which Outcome C could regress numeric:
- Law 1 becomes unconditional, filtering edges that v7.11 wasn't filtering. But v7.11's intent was always "root_cause", so Law 1 was already firing for every query. Making it unconditional is a no-op.

So the expected Phase 3 result: identical to v7.11's BASELINE (32/32 numeric, 4/6 keyword, 314/457 graph). The only delta is the intent distribution will be "removed" instead of "100% root_cause". If anything else moves, that's a clue something deeper changed.

---

## Open question for the user (deferred — not blocking)

Outcome C closes the door on intent-aware future work. If we ever want to differentiate traversal by query intent (e.g., for a future corpus with stronger directional asymmetry), we'd rebuild from scratch. The Phase 0a taxonomy + Phase 0b classifier-feasibility evidence in `logs/v7.12/` is durable documentation that this rebuild is *possible* on demand. I do not surface this as a blocking decision now — the prompt's anti-goal ("No 'let's just try a sharper prompt' iteration") clearly authorizes Outcome C if the data points there, and the data does.

---

## Sign-off

Proceeding to Phase 2 (Outcome C implementation) without surfacing to user. The criteria table lands unambiguously; v7.11 already validated the "both for everything" behavior; the change is reductive.
