# Phase 0c — Direction-Selection Value Experiment

**Method:** Run 10 queries (spanning all 5 Phase 0a categories) twice — once forced to `direction="forward"`, once forced to `direction="both"` — via a temporary env-var override (`KCQ_DIRECTION_OVERRIDE`) at [reasoner.py:117](../../reasoner.py#L117). Same graph state (314/457) for both passes via `--keep-graph`. Compare numeric pass, edges/query, trace overlap, and answer-text quality.

**Queries selected (10):** 4 numeric, 2 conceptual, 2 mechanism, 1 failure, 1 comparison. See [phase0c/questions_10.md](phase0c/questions_10.md).

**Caveat on query IDs:** the question-file parser renumbered FPGA topic-ids to positional `Q7`-`Q10`. The mapping is `Q7=Q34`, `Q8=TOPIC1-Q2`, `Q9=TOPIC1-Q1`, `Q10=TOPIC4-Q1`. Mapping applies to all tables below.

---

## Per-query comparison table

| query_id        | category            | fwd numeric | both numeric | fwd edges | both edges | trace overlap (fwd ∩ both / fwd / both) | fwd "wins"? |
|-----------------|---------------------|:-----------:|:------------:|----------:|-----------:|----------------------------------------|------------|
| ANA-Q1          | numeric             | ✓           | ✓            | 178       | 308        | 178 / 178 / 308 → fwd ⊂ both           | narrower-only |
| VEC-Q10         | numeric             | ✓           | ✓            | 190       | 312        | 190 / 190 / 312 → fwd ⊂ both           | narrower-only |
| GEO-Q4          | numeric             | ✓           | ✓            | 89        | 288        | 89 / 89 / 288 → fwd ⊂ both             | narrower-only |
| VEC-Q2          | numeric             | ✓           | ✓            | 197       | 315        | 197 / 197 / 315 → fwd ⊂ both           | narrower-only |
| GEO-Q1          | conceptual          | n/a         | n/a          | 85        | 288        | 85 / 85 / 288 → fwd ⊂ both             | narrower-only |
| VEC-Q8          | conceptual          | n/a         | n/a          | 191       | 314        | 191 / 191 / 314 → fwd ⊂ both           | narrower-only |
| Q7 (Q34)        | mechanism           | n/a         | n/a          | 197       | 312        | 197 / 197 / 312 → fwd ⊂ both           | narrower-only |
| Q8 (TOPIC1-Q2)  | mechanism           | n/a         | n/a          | 6 → 7*    | 65 → 66*   | 6 / 7 / 66 → fwd ⊂ both                | narrower-only |
| Q9 (TOPIC1-Q1)  | failure_diagnosis   | n/a         | n/a          | 4         | 63         | 4 / 4 / 63 → fwd ⊂ both                | narrower-only |
| Q10 (TOPIC4-Q1) | comparison          | n/a         | n/a          | 14 → 15*  | 70 → 71*   | 14 / 15 / 71 → fwd ⊂ both              | narrower-only |

\* small discrepancy between `edges_used_count` field (includes a trace-callback edge bump) and unique trace_edges set. Numbers above are the unique-set / field counts respectively.

**Trace overlap key finding:** in every query, `forward ⊂ both`. The forward edge set is always a *strict subset* of the both-direction edge set. The bidirectional walk just ADDS backward edges; it never replaces or substitutes. There is no query where forward-only surfaces an edge that both-direction misses.

---

## Aggregate metrics

| Metric | Forward | Both | Δ |
|---|---:|---:|---:|
| Numeric pass | 4 / 4 | 4 / 4 | 0 |
| Edges per query (avg) | 115.3 | 233.7 | **−118.4 (−50.7%)** |
| Cosmetic Final-Answer block emitted | 10 / 10 | 10 / 10 | 0 |

Raw side-by-side comparison: [phase0c/compare.json](phase0c/compare.json). Trace overlap: see `trace_overlap.py` output below.

---

## Answer-text spot checks

### Q9 (`TOPIC1-Q1`) — Failure diagnosis: metastability root cause

Expected (per `test_matrix_fpga.json`): must contain `setup time`, `hold time`, `metastability`; must NOT contain `clock skew is the primary cause`.

| Direction | First sentence |
|---|---|
| **Forward** | "The primary root cause of metastability stems from **clock skew**, which disrupts the precise timing relationships necessary for register operations." |
| **Both** | "The primary root cause of metastability is **clock skew**, which increases metastability with a high consensus weight of 0.90, as noted in the evidence table." |

**Both directions give the same wrong answer ("clock skew" as primary cause).** Neither passes the keyword check. The bidirectional walk does NOT recover the setup/hold causal chain on this corpus — at least not in the synthesis text. (The trace edges DO contain `concept_setup_time_violation → concept_metastability` in the both run, but the synthesis LLM picks `clock_skew` anyway because of consensus-weight ordering. This is a synthesis-prompt issue, not a direction issue.)

### Q8 (`TOPIC1-Q2`) — Mechanism: CDC chain

Forward (6 edges): describes metastability and 2FF synchronizer briefly.
Both (65 edges): same content + more context on asynchronous transfer.
**Verdict:** longer "both" answer has more padding; not obviously more correct.

### Numeric queries (ANA-Q1, VEC-Q10, GEO-Q4, VEC-Q2)
All four pass numerically in both directions. The "both" run includes 120+ additional edges that the synthesis LLM successfully ignores when extracting the Final Answer YAML block.

---

## Decision input

**Question: does forward direction ever WIN on a metric that improves correctness?**

- **Numeric correctness:** 4/4 in both directions. No win for forward.
- **Failure-diagnosis correctness (Q9):** both directions wrong. No win for forward (and no win for both, against the keyword rubric).
- **Conceptual / mechanism / comparison:** no objective grader; spot-check suggests roughly equivalent quality, with "both" producing longer text on a few queries.
- **Edges/query:** forward saves 50.7% on average. Per the prompt's decision rule: edge savings at zero correctness benefit does **not** count as a win.

**Forward NEVER wins on correctness for these 10 queries.**

This satisfies the criteria-table row:

| ≥4 distinct categories | Any phi4 accuracy | **Forward never wins** | → **Outcome C** |

---

## Secondary finding: cosmetic Final-Answer block is direction-independent

All 10 queries (numeric and non-numeric) emit a `### Final Answer / ```yaml` block in both forward and both directions. This is the MECH-Q4-style cosmetic block bug carried over from v7.10/v7.11; it's a synthesis-prompt issue, not a direction issue. Confirmed orthogonal to direction selection. Optional Phase 4a fix still relevant.

---

## What this rules in / out

**Rules out:** Outcome A (sharper taxonomy that drives direction). Even with a clean 5-category classification, the directions don't divide cleanly into "forward wins here / both wins there" patterns on this corpus. Both works universally on the numeric correctness; neither fixes the failure-diagnosis correctness loss (which is a synthesis issue, not traversal).

**Rules out:** Outcome B (different classifier). Same reason — even a perfect classifier would map to direction choices that don't differentially help. Phase 0b's 100% distinguishability means a deterministic classifier could land each category in its right bucket, but the buckets all collapse to the same "both" choice anyway.

**Rules in:** Outcome C (remove machinery). The intent → direction map is currently decorative. v7.11's effective behavior (everything → "both") is the right behavior; just make it explicit.

**Open question for Outcome C scope:** does intent classifier need to be removed *entirely* (per the prompt's strong reading), or just unwired from direction selection (conservative reading)? The intent string is also used by [law_enforcer.py:126](../../reasoning/law_enforcer.py#L126) Law 1 ("root-cause walks may only have physics/timing rank ≤ 1 as causes"). Since every v7.11 query classifies as `root_cause`, Law 1 currently fires universally. Removing intent entirely would either disable Law 1 or require it to be hardcoded-on. Phase 2 will pick.
