# v7.11 Phase 1b — mini-baseline (SymPy unit algebra + drift removal)

**Date:** 2026-05-12
**Reference:** `logs/v7.10/BASELINE.md` (32/32 numeric, 4/6 keyword, 314 nodes / 457 edges).
**Graph state:** 266 nodes / 436 edges (cold-rebuild reference; v7.10 drift removed in Phase 0).
**Runtime:** 6 folders, 34 min wall time (14:58 → 15:32). Cache + smaller graph yield significant speedup vs v7.10's 74 min.

---

## TL;DR

| Metric                     | v7.10   | v7.11 Phase 1b | Δ |
|----------------------------|--------:|---------------:|----|
| **Numeric pass**           | 32/32   | **32/32**       | 0   |
| **Keyword pass**           | 4/6     | **5/6**         | **+1** (VEC-Q21 recovered) |
| Graph nodes / edges        | 314/457 | 266/436         | drift removed (Phase 0) |
| Unit-match: match          | 5/32    | **31/32**       | **+26** |
| Unit-match: mismatch       | 2/32    | 1/32            | −1 (ANA-Q4 retained as genuine) |
| Unit-match: extracted_missing | 25/32 | 0/32           | −25 |

**Headline:** numeric pass unchanged; keyword +1; unit_match distribution transformed from 5/32 → 31/32. The 1 remaining mismatch (ANA-Q4 `units` vs `units²`) is a genuine dimensional difference correctly preserved by Tier 2 SymPy comparison.

---

## Pass/fail transitions vs v7.10

| qid                                | v7.10 | v7.11 | story |
|------------------------------------|:---:|:---:|-------|
| `linear_algebra:VEC-Q21`           | FAIL (keyword) | **PASS** | Drift removal produced a different synthesis output that contains the "theta" keyword. Returns to v7.8-era state. |

No numeric pass/fail changes from v7.10. Drift removal alone did not destabilize value extraction.

---

## Mid-flight parser robustness fixes

Two patches landed during Phase 1b before the final rescore:

**1. YAML block regex relaxed.** LIN-Q23 (volume after determinant transformation) initially failed because the LLM put prose between the `### Final Answer` header and the YAML fence:

```
### Final Answer
The absolute physical volume of the object following the transformation is **25.5 cubic meters**.

```yaml
value: 25.5
unit: "m³"
```
```

The v7.10 regex required only whitespace between header and fence (`\n+```yaml`). v7.11 patches the regex to `[\s\S]*?` and takes the first YAML block after the header. LIN-Q23 recovered to PASS via yaml_block (25.5).

**2. `°` → `degrees` Unicode normalization.** GEO-Q8's LLM emitted `unit: "°"` instead of `unit: "degrees"`; v7.10 string-equality matched but v7.11 Tier 1 normalization was missing the degree symbol. Added to `_UNIT_NORMALIZATIONS` map; unit_match recovered.

**3. Dimensionless token expansion.** Rubric authors use `roots` and `dimensions` for "count of things" answers (CPLX-Q7, LIN-Q22, LIN-Q25, linear_algebra Q26). LLM correctly emits `unit: ""` for these. Added both to `_DIMENSIONLESS_TOKENS`; 4 extracted_missing residuals resolved to match.

All three patches have focused tests in `tools/test_score_helpers.py`. 14/14 tests pass.

---

## Unit-match distribution (numeric questions only)

| verdict                | v7.10 | v7.11 | examples |
|------------------------|---:|---:|----------|
| match                  | 5  | **31** | CPLX-Q6 / BRG-Q1 / GEO-Q3-Q8 / VEC-Q1-Q19 / LIN-Q22-Q25 / Q23/Q24/Q26/Q27 |
| mismatch               | 2  | 1  | ANA-Q4 (`units` vs `units²` — genuine dimensional mismatch, preserved by Tier 2) |
| expected_missing       | 0  | 0  | — |
| extracted_missing      | 25 | 0  | — (all resolved via dimensionless-token expansion or Tier 1/2 comparison) |

The lone retained mismatch is ANA-Q4 ("area in units²"). Tier 2 SymPy correctly identifies `units` and `units²` as structurally different — a 2D measure is not the same as a 1D measure even if both rubric authors used the dimensionless `units` label. This is correct behavior.

---

## Per-folder summary

| folder                   | v7.10 numeric | v7.11 numeric | v7.10 keyword | v7.11 keyword |
|--------------------------|:---:|:---:|:---:|:---:|
| analytic_geometry        | 3/3 | 3/3 | — | — |
| complex_analysis         | 6/6 | 6/6 | — | — |
| fpga                     | 0/0 | 0/0 | — | — |
| geometry_and_topology    | 6/6 | 6/6 | — | — |
| linear_algebra           | 17/17 | 17/17 | 4/6 | **5/6** |
| mechanics                | 0/0 | 0/0 | — | — |

---

## What Phase 1b verifies

- ✅ Phase 1a SymPy unit comparison: no value-extraction regression. unit_match WARN flag now meaningfully distinguishes notation differences (resolved) from dimensional differences (preserved).
- ✅ Phase 0 drift removal: did not regress numeric pass; did help one keyword case (VEC-Q21).
- ✅ YAML parser robustness: LIN-Q23 case (prose between header and YAML fence) is now handled.

What Phase 1b does NOT verify (still pending Phase 3):
- Intent classifier sharpening — not yet applied. Phase 2 will rewrite the intent prompt and add per-intent direction selection.
- MECH-Q4 cosmetic block — Phase 2b.
