# v7.10 Phase 0 — Direction-flip regression set

## TL;DR

- **All 81 evaluation queries are classified `intent: "root_cause"`** by phi4. The intent classifier collapses every question to a single class in this corpus.
- Consequently, v7.9's Phase 0 intent-comparison fix (which made `intent == "root_cause"` actually evaluate True) flipped **the entire eval set** from bidirectional BFS to backward-only — not just LIN-Q25.
- v7.10 Phase 3's "forward + conditional backward for root_cause" change therefore reverts the **whole** corpus back to bidirectional union behaviour.
- Net result: Phase 3 effectively restores v7.8's traversal behaviour for every query, with the safety net that any future non-root_cause intent gets forward-only by default.

## Trace-edge asymmetry distribution

The full table of |v7.8-only − v7.9-only| > 5 trace edges per question (81 questions; abbreviated below):

| qid                | v7.8-only | v7.9-only | both | direction lost |
|--------------------|----------:|----------:|-----:|---------------|
| LIN-Q25            |   52      |   0       |  243 | LOST forward (centerpiece) |
| TOPIC5-Q1          |  326      |   0       |    7 | LOST forward |
| TOPIC6-Q1          |  335      |   0       |   11 | LOST forward |
| TOPIC1-Q2          |  238      |   0       |   40 | LOST forward |
| TOPIC8-Q1          |  216      |   0       |   25 | LOST forward |
| ... (76 more)      |  varies   |   varies  |  varies | LOST forward |
| TOPIC5-Q2          |   87      | 177       |   31 | gained backward (v7.9 only) |

**Pattern:** 80 of 81 queries lost forward edges; 1 (TOPIC5-Q2) actually gained backward-reachable edges, but its underlying pass/fail status was unchanged.

Full data captured in `logs/v7.8/eval/*.json` and `logs/v7.9/eval/*.json`; reproduce with the Phase 0 script in the v7.10 implementation prompt.

## Pass/fail transitions (v7.8 → v7.9)

Only **two** questions changed pass/fail status across the entire eval set:

| qid                            | v7.8 | v7.9 | expected | v7.8 extracted | v7.9 extracted | type    |
|--------------------------------|:----:|:----:|:--------:|:--------------:|:--------------:|---------|
| linear_algebra:LIN-Q25         | PASS | FAIL |   0.0    |      0.0       |      1.0       | numeric |
| linear_algebra:VEC-Q21         | FAIL | PASS |  theta   |     None       |     theta      | keyword |

**LIN-Q25** — the centerpiece. Forward-edge propagation (eigenvector → span) was needed; backward-only BFS dropped it. v7.10 Phase 3 must restore it.

**VEC-Q21** — the inverse risk. v7.9's backward-only BFS happened to make this keyword question pick up the `theta` token (a non-numeric pattern); v7.8's bidirectional union did not. Phase 3 reverting to bidirectional union for root_cause queries **may** flip this back to FAIL.

## Regression checklist for Phase 3

Phase 3 must:

1. ✅ **LIN-Q25 passes** (extracted 0.0).
2. ⚠ **VEC-Q21 status acknowledged.** If it reverts to FAIL, that recovers the v7.8 5/6 keyword baseline and is acceptable (not a v7.10 regression — it returns to the published-as-pre-v7.9 status). Note in BASELINE.md if it flips.
3. ✅ **All 29 other v7.9-passing numeric questions stay PASS** (the 30 minus LIN-Q25). Any new FAIL is a true regression — stop and re-examine.
4. ✅ **All 4 v7.9-passing keyword questions stay PASS** (the 5 minus VEC-Q21).

The bulk-corpus traversal-direction flip means Phase 3 is essentially an A/B test of v7.8 traversal vs v7.9 traversal across one numeric edit (LIN-Q25 expected to recover) and one keyword edit (VEC-Q21 expected to regress). Holding all 29+4 unchanged is the actual pass condition; the headline is "+1 numeric, ±0 to −1 keyword."

## Note on the always-root_cause intent

The fact that phi4 classifies every query as `root_cause` is itself a finding worth flagging for v7.11+ (Epistemic Schema Split). The intent classifier is doing no useful work on this corpus. Options for later:

- Sharpen the intent prompt to distinguish "what is X" (explanation) from "why does X happen" (root_cause).
- Drop the four-way taxonomy entirely if it adds no traversal signal.
- Move the bidirectional-union policy into the default and remove the conditional altogether.

Out of scope for v7.10. Flagged only.
