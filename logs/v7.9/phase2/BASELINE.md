# v7.9 Phase 2 baseline — adaptive entry-node selection

**Date:** 2026-05-12
**Comparison references:** `logs/v7.8/BASELINE.md` (31/32 numeric, 4/6 keyword) and `logs/v7.9/sanity/BASELINE.md` (intent-fix only, 31/32 + 5/6)
**Sprint commit:** `ae44793` (Phase 2 only — Phase 3 not yet applied)
**Wall-clock:** 35:49 (mechanics 2:18 · analytic_geometry 2:41 · geometry_and_topology 5:28 · complex_analysis 4:01 · fpga 5:36 · linear_algebra 15:45)

---

## Headline

| Metric | v7.8 | v7.9 sanity | **v7.9 phase2** | Δ vs sanity |
|---|---|---|---|---|
| Numeric pass | 31/32 (97%) | 31/32 (97%) | **31/32 (97%)** | 0 |
| Keyword pass | 4/6 (67%) | 5/6 (83%) | **5/6 (83%)** | 0 |
| Aggregate | 35/38 (92%) | 36/38 (95%) | **36/38 (95%)** | 0 |

Pass-rate gate passed (≥ v7.8 baseline maintained). Phase 2 is neutral on the pass-rate metric, which means we narrowed (FPGA) and widened (math) in the right places without contaminating the answers.

---

## Per-folder

| Folder | v7.8 num | sanity num | **phase2 num** | sanity edges | phase2 edges | sanity entry | phase2 entry |
|---|---|---|---|---|---|---|---|
| `mechanics` | 0/0 | 0/0 | 0/0 | 254 | 255 (+1) | 10.0 | 12.8 |
| `analytic_geometry` | 3/3 | 3/3 | 3/3 | 249 | 254 (+5) | 10.0 | 14.5 |
| `geometry_and_topology` | 5/6 | 6/6 | 6/6 | 250 | 252 (+2) | 10.0 | 14.5 |
| `complex_analysis` | 6/6 | 6/6 | 6/6 | 249 | 260 (+11) | 10.0 | 15.0 |
| `fpga` | 0/0 | 0/0 | 0/0 | 69 | **37 (−46%)** | 10.0 | **6.9** |
| `linear_algebra` | 17/17 + 4/6kw | 16/17 + 5/6kw | 16/17 + 5/6kw | 214 | 228 (+14) | 10.0 | 14.9 |

---

## Behavioral analysis — adaptive selector is doing what it should

The adaptive selector hits two opposite regimes cleanly:

### Math/physics folders → widens entry pool (14.5-15.0 avg)

Math/physics queries pull a small set of popular hubs (sine, cosine, force, acceleration, etc.) whose consensus scores cluster within the 25% gap of the top score. With the fixed `[:10]` the cap was clipping inside the tight cluster; the adaptive selector includes everything in-cluster up to `max_keep=15`, which is now the binding constraint instead of an arbitrary 10. Edges per query barely shift (+1 to +14) because the wider entry pool still BFS-explores roughly the same neighborhood; the additional entries are already strongly connected to the original top-10.

### FPGA folder → narrows entry pool (6.9 avg)

FPGA questions anchor on specific design patterns (clock_gating, two_ff_synchronizer, reset_synchronizer, etc.) with sharp score drop-offs after the top 1-3. The fixed `[:10]` was forcing 4-7 weak anchors per query that the gap_threshold=0.25 correctly rejects. Edges per query collapse from 69 (sanity) to 37 (phase2) — a 46% additional narrowing on top of what the Phase 0 intent fix already achieved (155→69).

---

## The math-narrowing the prompt wanted didn't happen — yet

The v7.9 plan's Phase 2 measurement target was math queries dropping from ~300 to ~150-220 edges. We're at ~250-260 — still in the over-traversal zone. Two factors:

1. Phase 0 (intent fix) already did the bulk of the math-narrowing: 305 → 254. Phase 2 was layered on top of that already-reduced baseline, not on top of v7.8's 305.
2. Phase 2 specifically widened the math entry pool (10 → 14.5), so the BFS started from MORE seed nodes. The fact that edges only went +1 to +11 means the seeds were strongly connected; the BFS didn't actually expand significantly. But the entry-widening neutralised any further narrowing.

Phase 3 (bridge-tier-aware decay) is where the math-narrowing should materialise: with `cross_pillar=0.65` (vs the legacy uniform 0.9), edges that cross from math into mechanics — exactly the contamination GEO-Q3's v7.8 trace showed (`concept_force → concept_acceleration` at the top) — attenuate to 0.18 at depth 4 (was 0.66). Same-subdomain edges at 0.95 propagate further than before. Cross-pillar contamination should drop, deeper-in-math edges should survive.

---

## Question-level shifts (vs sanity)

None. Same 31/32 numeric, same 5/6 keyword, same individual pass/fail outcomes. Phase 2 did not move any boundary cases. LIN-Q25 (regressed in sanity) remains regressed; this is a known consequence of the intent-fix that Phase 3 may not address without a separate fix for the directionality decision.

---

## Anti-goals (held)

- No traversal-direction logic changes.
- No synthesis prompt changes.
- No corpus changes.

---

## Decision

Pass-rate gate passed, behavior on FPGA confirms the adaptive selector works as designed, and entry-pool widening on math is acceptable as long as Phase 3's per-tier decay does the actual edge narrowing. **Proceed to Phase 3.**

If Phase 3's combined measurement still shows math queries above 250 edges, one round of parameter sweep on `gap_threshold` (e.g., 0.15) is in scope per the v7.9 plan's iteration note — tighter threshold would clip the math entry pool back closer to 10.
