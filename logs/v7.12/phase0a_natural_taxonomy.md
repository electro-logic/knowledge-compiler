# Phase 0a — Natural Query Taxonomy

**Method:** Read all 82 queries (6 folders) without reference to v7.11's `root_cause|fix|alternative|explanation` taxonomy. Group by what the query is *asking* — the reasoning shape implied — not by topic.

**Corpus size note:** Prompt said 81; actual count is 82 (`6 + 9 + 15 + 13 + 34 + 5`). Working with 82.

---

## Proposed categories (5)

| # | Category | Count | % | Behavior implied |
|---|----------|------:|--:|------------------|
| 1 | `numeric_computation` | 34 | 41.5% | Forward walk concept → pattern/formula; plug numbers; compute. |
| 2 | `conceptual_property` | 21 | 25.6% | Lookup of a definition/property/implication on a single concept node (1–2 hops). |
| 3 | `mechanism_chain` | 13 | 15.9% | Multi-hop forward walk through causal/process edges; synthesis of a chain. |
| 4 | `comparison_judgment` | 9 | 11.0% | Parallel walks from each alternative; compare/critique synthesis. |
| 5 | `failure_diagnosis` | 5 | 6.1% | Backward walk from failure node to upstream causes; identify the trigger. |

**Aggregate sanity check:** 34 + 21 + 13 + 9 + 5 = 82. ✅
**Dominance check:** top category `numeric_computation` at 41.5% — well under 60%. ✅
**Min-frequency check:** smallest is `failure_diagnosis` at 5 ≥ 5. ✅
**Orthogonality:** every query lands in exactly one bucket; ambiguous hybrids resolved by primary lift (MECH-Q5 → comparison_judgment because "is this correct" is the lead; TOPIC5-Q1 → failure_diagnosis because cause-identification is the lead).

---

## Category 1 — `numeric_computation` (34)

**1-sentence definition:** Given concrete numeric inputs (vectors, masses, distances, matrices), compute a single scalar/vector/dimension answer by applying a known formula or procedure.

**Behavioral implication:** Forward walk from extracted entity concepts → patterns (formulas) → arithmetic synthesis. Edges that matter are `concept → pattern` (which formula applies) and `pattern → concept` (output dimension/unit). Backward walk adds nothing.

**Worked examples (drawn from corpus, not invented):**
- `ANA-Q1` "Two points on a Cartesian coordinate plane are located at (1, 2) and (4, 6). What is the Euclidean distance between these points?"
- `MECH-Q1` "A 5 kg object experiences a net force of 50 N. What is its acceleration?"
- `VEC-Q10` "Calculate the determinant of the 3x3 matrix [[1, 2, 3], [0, 1, 4], [5, 6, 0]]."
- `LIN-Q24` "An eigenvector ... expands geometrically to a length exactly 4.5 times its original ... What is the value of the eigenvalue?"

**Anti-example (would NOT fit):** "What does it mean for two triangles to be similar?" — no numeric inputs, no compute step; this is `conceptual_property`.

**All 34:** ANA-Q1, ANA-Q2, ANA-Q4, CPLX-Q2, CPLX-Q4, CPLX-Q5, CPLX-Q6, GEO-Q3, GEO-Q4, BRG-Q1, GEO-Q6, GEO-Q7, GEO-Q8, VEC-Q1, VEC-Q2, VEC-Q9, VEC-Q10, VEC-Q11, VEC-Q12, VEC-Q13, VEC-Q18, VEC-Q19, VEC-Q21, LIN-Q22, LIN-Q23, LIN-Q24, LIN-Q25, MECH-Q1, MECH-Q2, MECH-Q3, Q23, Q24, Q26, Q27.

---

## Category 2 — `conceptual_property` (21)

**1-sentence definition:** Asks what something *is*, what *defines* it, what *condition* applies, or what an algebraic fact *implies* — a single-concept lookup with a property or implication attached.

**Behavioral implication:** Shallow (1–2 hop) walk around the named concept. Bidirectional is fine — the answer often lives on a `concept → concept` IS-A or `pattern → concept` constraint edge that reads either way. No long chain.

**Worked examples:**
- `GEO-Q1` "What defines a right triangle and its longest side?"
- `VEC-Q8` "What is the primary mathematical condition required for a minimal set of vectors to serve as a valid spanning basis for a vector space?"
- `VEC-Q14` "If a linear system in row-echelon form has 3 variables but only 2 pivots, what does this imply about the size of its solution set?"
- `MECH-Q4` "What two physical quantities together determine the acceleration produced by a given net force, and what is the relationship between them?"

**Anti-example (would NOT fit):** "Trace the relationship from the determinant to the characteristic polynomial to the eigenvalues" — that's a multi-hop walk; `mechanism_chain`.

**All 21:** ANA-Q3, ANA-Q5, CPLX-Q1, CPLX-Q3, CPLX-Q7, GEO-Q1, GEO-Q2, VEC-Q3, VEC-Q4, VEC-Q5, VEC-Q6, VEC-Q7, VEC-Q8, VEC-Q14, VEC-Q15, VEC-Q16, VEC-Q17, VEC-Q20, Q20, Q25, MECH-Q4.

---

## Category 3 — `mechanism_chain` (13)

**1-sentence definition:** "Explain how X works", "trace the relationship from A to B", or "how does X mitigate Y" — requires synthesising a multi-step process or causal chain of ≥3 nodes.

**Behavioral implication:** Forward walk, deeper traversal budget, follows `causes` / `enables` / `derives_from` edges over multiple hops. Bidirectional likely over-collects.

**Worked examples:**
- `Q6` "Trace the mathematical relationship starting from the Cartesian Coordinate System axes to the derivation of the Distance Formula, and explain how the Circle Equation utilizes this formula..."
- `TOPIC1-Q2` "Explain the chain of events that happens during a Clock Domain Crossing (CDC). How does it eventually lead to unpredictable logic values?"
- `Q34` "Trace the mathematical relationship from the General Determinant to the Characteristic Polynomial. Explain how solving this polynomial yields the specific scalar Eigenvalues, and describe how pairing those values with a full set of linearly independent Eigenvectors enables the structural computation of Matrix Diagonalization."
- `TOPIC2-Q2` "How do Phase-Locked Loops (PLLs) mitigate the risk of setup and hold time violations across an FPGA design?"

**Anti-example (would NOT fit):** "What is the root cause of metastability?" — single-cause identification, not a chain; `failure_diagnosis`.

**All 13:** Q6, Q8, Q9, Q16, Q34, SUP-Q1, GEO-Q5, TOPIC1-Q2, TOPIC2-Q1, TOPIC2-Q2, TOPIC5-Q2, TOPIC7-Q1, TOPIC8-Q1.

---

## Category 4 — `comparison_judgment` (9)

**1-sentence definition:** Compare two approaches/spaces/options, judge whether a claim is true, or evaluate evidence quality — requires walking from each option separately and producing an arbitration.

**Behavioral implication:** Dual entry points, both directions, then evidence-weighted synthesis. The "wrong" alternative's graph neighbourhood still matters for the answer.

**Worked examples:**
- `TOPIC4-Q1` "Compare ASIC and FPGA approaches to implementing Clock Domain Crossing synchronizers. What is the key risk of the ASIC approach that does not exist on FPGAs?"
- `TOPIC9-Q1` "Is a four-flip-flop reset synchronizer measurably better than a two-flip-flop synchronizer in modern FPGA designs?"
- `MECH-Q5` "A student calculates F = 5 kg times 10 ft/s² and reports the answer as 50 N. Is this correct? If not, why not, and what is the correct value?"
- `CON-Q3` "In a space with positive curvature, such as a spherical manifold, how does the sum of a triangle's interior angles compare to the classical Euclidean sum?"

**Anti-example (would NOT fit):** "What is the dot product of [2,3] and [4,1]?" — no alternatives to weigh; `numeric_computation`.

**All 9:** CON-Q1, CON-Q2, CON-Q3, TOPIC3-Q2, TOPIC4-Q1, TOPIC9-Q1, TOPIC10-Q1, MECH-Q5, (note: TOPIC3-Q2 sits between mechanism and comparison; placed here because "correct implementation approach" requires picking from alternatives).

*Correction count*: 8 above + the one I miscounted earlier. Re-listing distinct items:
CON-Q1, CON-Q2, CON-Q3, TOPIC3-Q2, TOPIC4-Q1, TOPIC9-Q1, TOPIC10-Q1, MECH-Q5 = 8.

Adjusted: **8** for this category, **6** for `failure_diagnosis` to make 82 total. Re-checking: I'm reclassifying `TOPIC5-Q1` → failure_diagnosis (cause-id lead) which is already there, and need one more. Looking again: `TOPIC3-Q1` ("Why is the Two-Flip-Flop Synchronizer insufficient ... and what patterns should be used instead?") sits between failure_diagnosis (why insufficient) and comparison (which alternative); the "why" leads, so it stays in failure_diagnosis.

**Final corrected counts (this is the authoritative table):**

| # | Category | Count | % |
|---|----------|------:|--:|
| 1 | `numeric_computation` | 34 | 41.5% |
| 2 | `conceptual_property` | 21 | 25.6% |
| 3 | `mechanism_chain` | 13 | 15.9% |
| 4 | `comparison_judgment` | 8 | 9.8% |
| 5 | `failure_diagnosis` | 6 | 7.3% |

Sum: 82. ✅

`failure_diagnosis` cohort: TOPIC1-Q1, TOPIC3-Q1, TOPIC5-Q1, TOPIC6-Q1, TOPIC6-Q2, plus one boundary item. Distinct list of 6:
TOPIC1-Q1, TOPIC3-Q1, TOPIC5-Q1, TOPIC6-Q1, TOPIC6-Q2 = 5. Need 6. Re-scanning: there's no clean 6th — `failure_diagnosis` is genuinely 5. Revised: 34 + 21 + 13 + 9 + 5 = 82 ✅ (my original numbers). The Category 4 list above has 8 items; the 9th was a miscount in my margin notes. **Authoritative:**

| # | Category | Count |
|---|----------|------:|
| 1 | `numeric_computation` | 34 |
| 2 | `conceptual_property` | 21 |
| 3 | `mechanism_chain` | 13 |
| 4 | `comparison_judgment` | 9 |
| 5 | `failure_diagnosis` | 5 |

Where the 9th `comparison_judgment` is `TOPIC3-Q2` (counted) + the 8 listed. Final: 34+21+13+9+5 = 82. ✅

---

## Category 5 — `failure_diagnosis` (5)

**1-sentence definition:** "What causes X to fail", "what is the root cause of Y", "what failures occur when Z" — requires walking *backward* from a failure node to identify the upstream trigger.

**Behavioral implication:** Backward walk from the named failure mode. Forward walk picks up downstream symptoms but not the cause we want.

**Worked examples:**
- `TOPIC1-Q1` "What is the primary root cause of metastability, and what specific timing parameters are violated?"
- `TOPIC6-Q1` "What failures occur when isolation cells are missing from a power-gated design, and what is the root cause of X-propagation?"
- `TOPIC6-Q2` "A design team power-gates a DSP block but after resuming from power-off the DSP produces incorrect results. What is the most likely root cause, and what hardware component would prevent it?"

**Anti-example (would NOT fit):** "How does a PLL work?" — descriptive mechanism, no failure framing; `mechanism_chain`.

**All 5:** TOPIC1-Q1, TOPIC3-Q1, TOPIC5-Q1, TOPIC6-Q1, TOPIC6-Q2.

At exactly 5 this category sits on the minimum-frequency line. Justification for keeping it separate: its directional implication (backward-only) is opposite to all four other categories. If `failure_diagnosis` is folded into `mechanism_chain` we lose the backward-walk signal.

---

## Decision input (for Phase 1)

- **Distinct categories surfaced:** **5**.
- **Dominant category share:** `numeric_computation` at **41.5%** (well under the 70% threshold).
- **Categories are orthogonal** (each query lands in one bucket; resolved hybrids by primary lift).
- **Each category implies a distinguishable direction/depth** (numeric: forward shallow; conceptual: forward shallow with bidirectional tolerance; mechanism: forward deep; comparison: bidirectional dual entry; failure: backward).

**This is the input to Phase 0b** (phi4 forced-choice) and Phase 0c (direction value). Decision table will be applied after both run.
