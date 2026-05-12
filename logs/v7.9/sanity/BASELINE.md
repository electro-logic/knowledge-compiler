# v7.9 Phase 1 sanity baseline

**Date:** 2026-05-12
**Comparison reference:** `logs/v7.8/BASELINE.md` (31/32 numeric, 4/6 keyword)
**Sprint commit:** `0275c1d` (intent dict coercion — Phase 0a/b only; no traversal changes yet)
**Wall-clock:** 34:49 (mechanics 2:04 · analytic_geometry 2:23 · geometry_and_topology 5:23 · complex_analysis 3:44 · fpga 5:58 · linear_algebra 15:17). Cache fully hot.

---

## Headline

| Metric | v7.8 | v7.9 sanity | Δ |
|---|---|---|---|
| Numeric pass | 31/32 (97%) | **31/32 (97%)** | 0 |
| Keyword pass | 4/6 (67%) | **5/6 (83%)** | +1 |
| Aggregate | 35/38 (92%) | **36/38 (95%)** | +1 |

Net effect of the intent dict coercion fix alone: aggregate pass rate up by 1 question. The numeric total is unchanged but with movement underneath (see "Question-level shifts" below).

---

## Per-folder

| Folder | v7.8 numeric | v7.9 sanity numeric | Δ |
|---|---|---|---|
| `mechanics` | 0/0 (qualitative) | 0/0 | 0 |
| `analytic_geometry` | 3/3 | 3/3 | 0 |
| `geometry_and_topology` | 5/6 | **6/6** | +1 |
| `complex_analysis` | 6/6 | 6/6 | 0 |
| `fpga` | 0/0 (qualitative) | 0/0 | 0 |
| `linear_algebra` | 17/17 numeric · 4/6 keyword | 16/17 numeric · **5/6 keyword** | -1 num · +1 kw |

---

## Question-level shifts

### Recovered

- **GEO-Q3 — Trigonometric Application (Right Triangle 30°):** v7.8 was the case-2 failure documented in `logs/v7.8/BASELINE.md` — the synthesis answer contained a `value: 5.0` YAML block but without the `### Final Answer` header, so the parser fell through to whole-answer regex and grabbed `30` from "30°". v7.9 sanity emits the proper header and extracts 5.0 via `yaml_block`. Plausible cause: backward-BFS narrows the evidence matrix enough that the LLM stays on the structured-output rail.

- **VEC-Q21 — Projection Angular Relationship (keyword: "theta"):** v7.8 produced an answer that didn't contain the keyword. v7.9 sanity emits a final answer block with `value: theta` and the synthesis prose now includes "θ" explicitly. Same proposed mechanism — narrower traversal, cleaner output.

### Regressed

- **LIN-Q25 — Kernel Geometry Check:** v7.8 correctly extracted `value: 0.0`. v7.9 sanity emits `value: 1` (LLM said "a line" / 1-dimensional). This is exactly the prompt's anticipated "question relied on `direction == 'both'`" case — the LLM was previously seeing forward AND backward evidence and answering correctly; with backward-only it lost a critical edge and answered wrongly. **Disposition:** not gating because the total numeric is unchanged (31/32) and the prompt allows up to 1 regression. Logged here for the Phase 4 combined-measurement review.

---

## Edges-per-query (intent of v7.9 — narrow over-traversal)

| Folder | v7.8 avg | v7.9 sanity avg | Δ |
|---|---|---|---|
| `mechanics` | 305.0 | 254.4 | −50.6 |
| `analytic_geometry` | 307.0 | 249.0 | −58.0 |
| `geometry_and_topology` | 305.3 | 250.0 | −55.3 |
| `complex_analysis` | 313.1 | 249.4 | −63.7 |
| `fpga` | 155.5 | **68.7** | −86.8 (−56%) |
| `linear_algebra` | 314.1 | 214.4 | −99.8 |

Phase 0 alone narrows traversal by ~50-100 edges per query across all folders. FPGA drops most dramatically (155→69, −56%) because FPGA questions skew toward `root_cause` intent ("why does X cause Y?") — backward-BFS visits roughly half the edges of bidirectional. Math folders drop ~20-30% — fewer root_cause classifications but still significant. The prompt's Phase 2 target (math queries 300→200) is half-achieved by Phase 0 alone.

---

## Anti-goals (held)

- No traversal changes yet — Phase 2 (`_select_entry_nodes`) and Phase 3 (`TIER_DECAY`) are staged in working copy but not committed.
- No corpus changes.
- No synthesis prompt changes.

---

## Decision

Proceed to Phase 2 (adaptive entry-node selection). Phase 0 alone is a net positive on the pass-rate metric and an unambiguous win on the narrowing metric.
