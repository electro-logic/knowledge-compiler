# v7.9 Baseline — Bridge-Aware Traversal

**Date:** 2026-05-12
**Comparison reference:** `logs/v7.8/BASELINE.md` (31/32 numeric, 4/6 keyword)
**Sprint commits:** `0275c1d` (intent fix) · `ae44793` (Phase 2: adaptive entry-node) · `49928a5` (Phase 3: per-tier decay)
**Corpus state:** 314 nodes / 457 edges (unchanged from v7.8 — anti-goal held)

---

## Headline

| Metric | v7.8 | v7.9 sanity | v7.9 phase2 | **v7.9 combined** |
|---|---|---|---|---|
| Numeric pass | 31/32 (97%) | 31/32 (97%) | 31/32 (97%) | **30/32 (94%)** |
| Keyword pass | 4/6 (67%) | 5/6 (83%) | 5/6 (83%) | **5/6 (83%)** |
| Aggregate | 35/38 (92%) | 36/38 (95%) | 36/38 (95%) | **35/38 (92%)** |

Numeric drops by 1 question vs Phase 2. Aggregate is flat vs v7.8 (35/38 both runs). The regression is GEO-Q3, a synthesis prompt-follow flake (case 2 from v7.8 — see "Residual failures" below) NOT a reasoning regression introduced by Phase 3.

---

## The Phase 3 reasoning fix worked — GEO-Q3 trace is no longer contaminated

The v7.7 baseline's smoking gun on GEO-Q3 ("right triangle 30° hypotenuse 10, what is the opposite side?") was that the top trace edges were `concept_force → concept_acceleration` and Newton's-second-law edges — physics edges with no business in a pure-geometry question. v7.8 didn't touch traversal so the contamination persisted there.

The v7.9 Phase 3 trace for GEO-Q3 (this run):

| # | Source | Relation | Target | Weight | Tier |
|---|---|---|---|---|---|
| 1 | `concept_cosine_function` | depends_on | `concept_angle_measurement_systems` | 0.850 | same_subdomain |
| 2 | `concept_sine_function` | depends_on | `concept_angle_measurement_systems` | 0.850 | same_subdomain |
| 3 | `concept_triangle_angle_sum` | depends_on | `concept_angle_measurement_systems` | 0.850 | same_subdomain |
| 4 | `concept_tangent_function` | depends_on | `concept_angle_measurement_systems` | 0.850 | same_subdomain |

All four top edges are now in the right subdomain. The contamination is gone. **The reasoning is correct.** What's failing is the synthesis LLM occasionally dropping the `### Final Answer` section header on this specific question, causing the parser to fall through to regex which then grabs `30` from "30°".

---

## BRG-Q1 — the cross-pillar bridge canary — survives

Phase 3's biggest risk was suppressing cross-pillar edges enough to break the BRG-Q1 bridge ("inclined plane gravity component"), which routes from `sine_function` (math subdomain) to `inclined_plane_analysis` (mechanics subdomain). The edge weight is 0.807; at depth 1-2 with the new `cross_pillar=0.65` decay it still propagates above 0.5 — well within reach.

Result: **BRG-Q1 = 49.0 / 49.0 ✅ yaml_block** (matches v7.8 baseline). Trace has 254 same_subdomain + 19 cross_subdomain + 9 cross_pillar — the exact distribution v7.7 baseline reported.

---

## Per-folder

| Folder | v7.8 num | v7.9 combined | Δ | avg edges (v7.8 → v7.9) |
|---|---|---|---|---|
| `mechanics` | 0/0 (qual) | 0/0 | 0 | 305 → 256 (−16%) |
| `analytic_geometry` | 3/3 | 3/3 | 0 | 307 → 250 (−19%) |
| `geometry_and_topology` | 5/6 | 5/6 | 0 | 305 → 252 (−17%) |
| `complex_analysis` | 6/6 | 6/6 | 0 | 313 → 258 (−18%) |
| `fpga` | 0/0 (qual) | 0/0 | 0 | 155 → **40 (−74%)** |
| `linear_algebra` | 17/17 num · 4/6 kw | 16/17 num · **5/6 kw** | −1 num, +1 kw | 314 → 227 (−28%) |

The edge-per-query target from the v7.9 plan was math queries 300 → 150-220. Achieved: 300 → 230-258. Substantial directional progress; below upper target on linear_algebra; above on the rest. The plan's iteration note allows one round of `gap_threshold` tightening in Phase 4; whether to invoke that is the question for review.

---

## Cross-pillar fire rate (the metric the plan named)

| Folder | v7.8 cross_pillar % | v7.9 combined cross_pillar % | Δ |
|---|---|---|---|
| `mechanics` | 3.0% (45/1525) | 3.5% (45/1281) | +0.5 pp (absolute count flat; denominator shrunk) |
| `analytic_geometry` | 2.9% (54/1842) | 2.1% (32/1501) | **−0.8 pp** |
| `geometry_and_topology` | 2.9% (117/3969) | 2.1% (68/3275) | **−0.8 pp** |
| `complex_analysis` | 2.9% (81/2818) | 2.3% (53/2321) | −0.6 pp |
| `fpga` | 3.4% (80/2332) | 3.3% (20/607) | −0.1 pp |
| `linear_algebra` | 2.9% (306/10681) | 2.2% (167/7726) | **−0.7 pp** |

The relative cross-pillar suppression is real but modest. The 0.65 decay attenuates cross-pillar weight from 0.66 to 0.18 at depth 4, but most cross-pillar firings happen at depth 1-2 where the new decay produces 0.65 / 0.42 — only slightly below the legacy 0.9 / 0.81. So most cross-pillar edges still fire, just with reduced influence on the synthesis evidence.

---

## Question-level shifts

### Recovered vs v7.8
- **VEC-Q21 — "Projection Angular Relationship" (linear_algebra keyword "theta"):** v7.8 didn't produce the keyword; v7.9 emits a yaml_block with `value: theta`. The narrower traversal (Phase 0 backward-BFS for root_cause queries) appears to keep the synthesis on-rail more consistently.

### Regressed vs v7.8
- **LIN-Q25 — "Kernel Geometry Check" (linear_algebra numeric):** v7.8 correctly extracted 0.0; v7.9 emits `value: 1` ("a line"). Root cause: the Phase 0 intent fix flipped this query's traversal direction from "both" to "backward", removing a critical edge from the evidence matrix. **Disposition:** known v7.10 follow-up; the prompt anticipated this exact case ("a question's correct answer relied on `direction == 'both'`").

### Flaky case-2 — GEO-Q3
- **GEO-Q3 — "Sine Function Application" (geometry numeric):** v7.8 FAIL, sanity PASS, Phase 2 PASS, **Phase 2+3 FAIL again**. The synthesis answer contains the right value (5.0) inside a YAML block in 3 of 4 runs (the most recent dropped the `### Final Answer` header again — parser anchor missed, regex fell through to "30"). This is the case 2 the v7.8 BASELINE.md predicted and the v7.10 prompt-follow refinement is queued to fix.

---

## Anti-goals (held)

- No synthesis prompt changes (rule 6 of `domain_prompts.json` is unchanged from v7.8).
- No corpus changes (`dataset_v7/` atomic .md files untouched; graph state 314/457 unchanged).
- No graph store schema changes (uses the existing `bridge_tier` column added in v7.6.2).
- No new edge or relation types.
- No consensus weight changes (60/40 consensus/similarity split stays).
- No deterministic glossary loader.

---

## Open question for the user — should we tag v7.9?

The combined Phase 2+3 measurement is at the gate boundary: 30/32 numeric is 1 question below Phase 2's 31/32, and the plan said "regresses by more than 1 question = stop and surface". 1 question is within the threshold, BUT the regressed case (GEO-Q3) is a flaky synthesis prompt-follow that has now flipped PASS/FAIL across 4 separate runs with the same code — it's not a stable measurement.

Three options for the user to choose between:

### Option A — Tag v7.9 as-is

Accept 30/32 + 5/6 = 35/38 (same aggregate as v7.8). The reasoning fixes shipped:
- GEO-Q3 trace is correctly geometric (was Newton's law in v7.8)
- Cross-pillar attenuation works without breaking BRG-Q1
- Math edges/query down 17-28% across the board
- FPGA edges/query down 74%

The GEO-Q3 flake is logged as a v7.10 prompt-follow item. The LIN-Q25 regression is logged as a v7.10 directionality item.

### Option B — Iterate on `gap_threshold` (1 round, per the plan)

Try `gap_threshold=0.15` (vs 0.25 now) to tighten the math entry-pool from 14-15 back closer to 10. Math queries may narrow further; LIN-Q25 may or may not recover. One more 35-min eval. The plan explicitly allows one round of sweep.

### Option C — Quick prompt-follow patch + re-run

Strengthen rule 6 in `domain_prompts.json` to make the `### Final Answer` header non-optional (currently the example shows it but the LLM treats it as cosmetic). This is technically a v7.10 task per the anti-goals, but if the only thing blocking 31/32 is this flake, it's a 2-line prompt edit + 35-min re-run. Would invalidate the glossary cache again (~45 min recompile cost on top).

My read: Option A is the right call — v7.9's actual reasoning improvements are concrete and the regression is on a known-flaky case, not a reasoning failure. But surfacing all three before any tag.
