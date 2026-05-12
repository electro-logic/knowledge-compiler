# v7.10 Baseline — Carryover Cleanup Sprint

**Date:** 2026-05-12
**Reference:** `logs/v7.9/BASELINE.md` (30/32 numeric, 5/6 keyword, 314 nodes / 457 edges)
**Graph integrity:** 314 nodes / 457 edges — unchanged from v7.9.
**Runtime:** 6 folders, cache-hot, 74 min wall time (12:36 → 13:50).

---

## TL;DR

| Metric                       | v7.9    | v7.10   | Δ          |
|------------------------------|--------:|--------:|-----------:|
| **Numeric pass**             | 30/32   | **32/32** | **+2**     |
| **Keyword pass**             | 5/6     | 4/6     | −1 (predicted) |
| Graph nodes / edges          | 314/457 | 314/457 | ±0         |
| Unit-match (numeric, WARN)   | n/a     | 5 match / 2 mismatch / 25 extracted_missing | new |

**Headline:** Full numeric pass rate. v7.8+v7.9 carryover issues resolved. One predicted keyword regression (VEC-Q21) returns the keyword baseline to its v7.8-era state.

---

## Three pass/fail transitions

| qid                                      | v7.9 | v7.10 | extracted    | story |
|------------------------------------------|:----:|:-----:|--------------|-------|
| `geometry_and_topology:GEO-Q3`           | FAIL | **PASS** | 30.0 → **5.0** | Phase 2a: `### Final Answer` header is now mandatory in the prompt; the LLM stopped intermittently dropping it; the parser anchors on it; yaml_block path extracts 5.0 cleanly instead of regex-grabbing `30` from "30°". |
| `linear_algebra:LIN-Q25`                 | FAIL | **PASS** | 1.0 → **0.0**  | Phase 3: bidirectional union for root_cause queries restored the eigenvector → span forward edge propagation. Synthesis now correctly distinguishes the 0-dimensional eigenvector image from the 1-dimensional span. 316 trace edges. |
| `linear_algebra:VEC-Q21`                 | PASS | **FAIL** | "theta" → None | Predicted in Phase 0 regression set. v7.9's backward-only side effect had accidentally lifted the "theta" keyword into the answer text; v7.10's bidirectional walk produces a different answer that lacks the substring. Returns to v7.8-era state. |

---

## Per-folder numeric / edges-per-query

| folder                  | numeric pass v7.9 | numeric pass v7.10 | avg edges v7.9 | avg edges v7.10 | Δ edges |
|-------------------------|:-----------------:|:------------------:|---------------:|----------------:|--------:|
| analytic_geometry       | 3/3               | 3/3                | 250.2          | 307.5           | +57.3   |
| complex_analysis        | 6/6               | 6/6                | 257.9          | 314.9           | +57.0   |
| **geometry_and_topology** | 5/6             | **6/6**            | 251.9          | 309.5           | +57.6   |
| **linear_algebra**      | 16/17             | **17/17**          | 227.2          | 307.6           | +80.4   |
| fpga                    | 0/0 (all qual.)   | 0/0                | 40.5           | 78.7            | +38.2   |
| mechanics               | 0/0 (all qual.)   | 0/0                | 256.2          | 315.4           | +59.2   |

**Edges/query rose ~50–80 across every folder.** This is the Phase 3 bidirectional-union footprint. Phase 0 confirmed all 81 corpus queries are classified `root_cause` by phi4 (the intent classifier collapses every question to one class in this corpus), so v7.9's backward-only walk was running over the entire eval. v7.10 restores the forward leg, doubling the per-query edge harvest for FPGA queries (40.5 → 78.7) and adding ~25% to math queries (~250 → ~310). This partially reverses v7.9's "FPGA −74% edges/query" headline; same-subdomain edges still dominate (per-tier decay table unchanged), so the deepest semantic noise is still pruned.

---

## Unit-match distribution (new in v7.10)

Phase 4 introduced WARN-only unit comparison. String equality after `.strip().lower()`. Value tolerance alone controls pass/fail; unit-mismatch is observational.

| verdict                | count | examples |
|------------------------|------:|----------|
| match                  | 5     | CPLX-Q6 / BRG-Q1 (N) / GEO-Q7 / GEO-Q8 / VEC-Q19 (all degrees) |
| mismatch               | 2     | ANA-Q4 ("units" vs "units²"), LIN-Q23 ("m\*\*3" vs "m³") |
| expected_missing       | 0     | — (every numeric question now has `expected_unit` populated after Phase 4b SUP-VEC7 backfill) |
| extracted_missing      | 25    | LLM emits `unit: ""` for dimensionless / scalar answers; the rubric specifies `"units"` or `"scalar"` for those |

Both mismatches are notation differences (Unicode superscript vs SymPy `**` form; dimensional power vs base). Numerics still pass. Flagged for v7.11 (SymPy unit algebra) — beyond the v7.10 string-equality scope.

---

## What v7.10 closed (six items from the prompt)

| # | Item                                 | Phase | Outcome |
|---|--------------------------------------|:-----:|---------|
| 1 | Narrower cache key                   | 1     | ✅ Synthesis edits no longer trigger glossary recompiles. One-time recompile cost (~52 min) lands during the v7.10 first build. Verified: synthesis edit produces unchanged hash; extraction edit changes it. |
| 2 | GEO-Q3 prompt anchor (header)        | 2a    | ✅ Header is now mandatory and verbatim. GEO-Q3 yaml_block extraction works. |
| 3 | Mechanics rule 6 sharpening          | 2b    | 🟡 Partial. Pure qualitative MECH-Q4 still emits a junk block (`value: 1.0`); 4/5 mechanics emissions are appropriate (3 genuinely numeric + 1 hybrid). Cosmetic; no scoring impact. Iterate in v7.11. |
| 4 | LIN-Q25 directionality fix           | 3     | ✅ Bidirectional union restored forward propagation. LIN-Q25 passes; no other v7.9-passing question regressed (VEC-Q21 was a predicted backward-only-side-effect return). |
| 5 | expected_unit validation             | 4     | ✅ score_numeric returns 5-tuple with unit_match; analyzer + UI surface it; questions backfilled (31→32). WARN-only; no false negatives. |
| 6 | main.py:138 stale string             | 5     | ✅ `v7.8.0` → `v8.0`. |

---

## Phase 0 finding (for the record)

Every one of the 81 evaluation queries is classified `intent: "root_cause"` by phi4. The four-way taxonomy (`root_cause` / `fix` / `alternative` / `explanation`) is doing no useful work on this corpus. v7.10 keeps the intent-driven direction-selection structure for forward compatibility, but in practice every query in this corpus now takes the bidirectional branch. Two options for v7.11+:

1. Sharpen the intent prompt to actually distinguish "what is X" vs "why does X happen".
2. Remove the four-way taxonomy if it adds no traversal signal and just default to bidirectional union.

Out of scope for v7.10. Flagged in `logs/v7.10/phase0_direction_flips.md`.

---

## Linter / audit paranoia pass

- `tools/yaml_linter.py --dataset ./dataset_v7` — **135 passed / 0 failed / 135 total**.
- `tools/corpus_audit.py` — 127 atomic files, 127 node IDs, 278 relation references, **0 dangling targets**.

---

## Known follow-ups (v7.11+ territory, not in v7.10)

- **Mechanics rule 6** still emits a block on MECH-Q4 (pure qualitative). Phase 2b sharpening was partial; one more prompt iteration may eliminate it. Cosmetic.
- **SymPy unit algebra.** The two v7.10 unit mismatches ("units²" vs "units"; "m³" vs "m\*\*3") would resolve under dimensional-equivalence comparison. v7.10 ships with string-equality only by design.
- **Intent classifier always returns root_cause.** The intent prompt could be sharpened, or the taxonomy collapsed; this informs the Epistemic Schema Split planned for v7.11.
- **gap_threshold sweep to 0.15.** Not run; v7.9 baseline math edges/query of ~250 already rose to ~310 in v7.10. If the new headline numbers want trimming, a sweep makes sense; otherwise defer.

---

## Anti-goals (held)

- No corpus content changes.
- No traversal-knob retuning (TIER_DECAY unchanged; gap_threshold = 0.25 stays).
- No SymPy unit algebra (string equality only).
- No CHANGELOG historical corrections.
- No tagging until user reviews the headline numbers above.
