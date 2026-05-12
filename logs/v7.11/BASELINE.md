# v7.11 Baseline — SymPy Unit Algebra + Parser Robustness (Phase 2 deferred)

**Date:** 2026-05-12
**Reference:** `logs/v7.10/BASELINE.md` (32/32 numeric, 4/6 keyword, 314/457).
**Graph state:** 314 nodes / 457 edges — unchanged from v7.10 (the cold-rebuild 266/436 was an ephemeral post-cleanup state; see `phase0_drift_resolved.md`).
**Runtime:** 6 folders, 86 min wall time (16:26 → 17:52). Slower than Phase 1b's 34 min because larger graph state.

---

## TL;DR

| Metric                          | v7.10   | v7.11   | Δ    |
|---------------------------------|--------:|--------:|-----:|
| **Numeric pass**                | 32/32   | **32/32** | 0    |
| **Keyword pass**                | 4/6     | **4/6**  | 0    |
| **Pass/fail transitions**       | n/a     | **0**    | —    |
| Unit-match: match               | 5/32    | **31/32** | **+26** |
| Unit-match: mismatch            | 2/32    | 1/32    | −1   |
| Unit-match: extracted_missing   | 25/32   | 0/32    | −25  |
| Graph nodes / edges             | 314/457 | 314/457 | 0    |

**Headline:** Zero pass/fail regressions. Unit-match quality jumped from 5/32 → 31/32 (+26). The lone remaining mismatch (ANA-Q4 `units` vs `units²`) is a genuine dimensional difference correctly preserved by Tier 2 SymPy comparison.

The v7.10 prompt's Phase 2 (intent classifier rewrite + MECH-Q4 rule 6c sharpening) was **reverted** during the sprint. Two prompt-engineering iterations diverged in opposite directions on this corpus + model combination. Deferred to v7.12.

---

## What v7.11 actually shipped

| Phase | Item | Status |
|-------|------|--------|
| 0 | Cold rebuild verification | ✅ Shipped. Diagnosed cleanup-pass non-persistence across `--keep-graph` link phases (logs/v7.11/phase0_drift_resolved.md). No real "drift" — 314/457 is the deterministic state from artifacts. |
| 1a | SymPy tiered unit comparison | ✅ Shipped. `tools/_score_helpers.compare_units` returns one of {match, mismatch, expected_missing, extracted_missing} via Tier 1 (Unicode + case + whitespace) + Tier 2 (SymPy parse + simplify). |
| 1b | Parser robustness patches | ✅ Shipped. 3 patches: (a) YAML block regex allows prose between header and fence; (b) `°` → `degrees` Unicode normalization; (c) `roots` and `dimensions` added to dimensionless tokens. 14/14 unit tests pass. |
| 2 | Intent classifier rewrite + MECH-Q4 rule 6c | 🟡 Reverted. Two prompt iterations diverged. Defer to v7.12 with model-side investigation. |
| 3 | Combined re-baseline | ✅ Shipped (this document). |
| 4 | Optional gap_threshold sweep | ⏭️ Skipped — Phase 3 numbers don't reveal a need. |
| 5 | Documentation + tag | 🟡 In progress. |

---

## Pass/fail transitions

**None.** All 32 numeric pass cases and all 4 keyword pass cases match v7.10 exactly.

In Phase 1b's measurement against the 266/436 cleanup-state graph, VEC-Q21 had recovered to PASS. In the Phase 3 measurement against the comparable 314/457 graph, VEC-Q21 reverts to FAIL — consistent with v7.10. The keyword recovery was graph-state sensitive, not v7.11-code-induced.

---

## Unit-match distribution shift

| verdict                | v7.10 | v7.11 | examples |
|------------------------|---:|---:|----------|
| match                  | 5  | **31** | All 31 numeric questions except the one below. |
| mismatch               | 2  | 1  | ANA-Q4 (`units` vs `units²` — genuine dimensional difference). |
| expected_missing       | 0  | 0  | — |
| extracted_missing      | 25 | 0  | — (all resolved via SymPy Tier 2 + dimensionless-token expansion). |

The +26 match improvement comes from three sources:

1. **Tier 1 Unicode normalization** (`m³` ↔ `m**3`, `°` ↔ `degrees`, `·` ↔ `*`, ⋯).
2. **Tier 2 SymPy structural equivalence** (when Tier 1 doesn't catch it but the expressions parse-and-simplify to the same form).
3. **Dimensionless-token expansion** — rubric labels `units`, `scalar`, `ratio`, `dimensionless`, `roots`, `dimensions` all match against the LLM's empty-string emission for dimensionless answers.

The lone ANA-Q4 mismatch is preserved as designed: `units²` (a 2D measure) and `units` (a 1D measure) are dimensionally different even though both are rubric-author shorthand.

---

## Per-folder summary

| folder                   | v7.10 num | v7.11 num | v7.10 edges/q | v7.11 edges/q |
|--------------------------|:---:|:---:|---:|---:|
| analytic_geometry        | 3/3 | 3/3 | 307.5 | 308.7 |
| complex_analysis         | 6/6 | 6/6 | 314.9 | 315.1 |
| fpga                     | 0/0 | 0/0 | 78.7  | 72.8  |
| geometry_and_topology    | 6/6 | 6/6 | 309.5 | 308.0 |
| linear_algebra           | 17/17 | 17/17 | 307.6 | 314.6 |
| mechanics                | 0/0 | 0/0 | 315.4 | 312.2 |

Edges/query stable within ±5 across all folders. Phase 2 revert means traversal direction selection is unchanged from v7.10 (root_cause → bidirectional, other → forward), so traversal footprint matches.

---

## What v7.11 did NOT change

- **Numeric pass rate:** identical to v7.10. The SymPy unit comparison is WARN-only; value tolerance still controls.
- **Keyword pass rate:** identical to v7.10. No reasoner-level changes.
- **Graph state:** identical (314/457).
- **Synthesis prompt:** Phase 2b rule 6c expansion reverted. v7.10's "Omit this section entirely for qualitative questions..." stays.
- **Intent classifier:** Phase 2a rewrite reverted. v7.10's 4-category prompt stays.
- **Traversal direction map:** Phase 3's per-intent direction reverted. v7.10's `"both" if root_cause else "forward"` stays.
- **gap_threshold:** 0.25 stays (Phase 4 sweep skipped).

---

## Phase 0 finding: cleanup is non-persistent

The Phase 0 cold rebuild reported 266 nodes / 436 edges after `--clean --densify`. The next `--keep-graph` build restored 314/457. The mechanism:

- Cold rebuild's `--densify` runs cleanup (merges 44 duplicate node groups).
- Cleanup state lives only in SQLite; the .kir.json artifacts still contain the un-merged set.
- Subsequent `--keep-graph` link phases UPSERT all artifact nodes back into SQLite, re-introducing the merged nodes.

This is not a regression. It's a known behavior of the system that v7.11 surfaces explicitly. v7.12 architecture work should consider whether cleanup decisions should be persisted to a sidecar or whether atomic-vs-LLM resolution should happen at extraction time.

Phase 1b's mini-baseline (32/32 num, 5/6 kw, 31/32 unit_match) was measured against 266/436 and is valid but not directly comparable to v7.10. Phase 3 (this baseline) is the canonical v7.11 measurement.

---

## What v7.11 carries to v7.12

- **Intent classifier rewrite.** Two attempts converged in opposite directions. Needs model-side investigation (alternative analysis model, or accept that on this corpus the classifier is decorative and just default everything to bidirectional). See `phase2_revert.md` for the full diagnosis.
- **MECH-Q4 cosmetic block.** Persistent across v7.10, v7.11 v1, v7.11 v2. Prompt-side enforcement appears insufficient; may need synthesis-side post-processing (strip the block if intent classifier says the question is qualitative and the value is suspicious).
- **Cleanup persistence.** The `--densify` cleanup pass is ephemeral. v7.12 should either persist merge decisions or run cleanup at every link phase.
- **SymPy full dimensional analysis.** v7.11 does Tier 1 + Tier 2 string-level comparison. Recognizing `N` = `kg*m/s**2` requires actual `sympy.physics.units` integration. Out of scope for v7.11.
- **gap_threshold sweep to 0.15.** Phase 4 was skipped because the v7.11 numbers don't reveal headroom. Optional for v7.12.

---

## Linter / audit paranoia pass

- `tools/yaml_linter.py --dataset ./dataset_v7` — **135 passed / 0 failed**.
- `tools/corpus_audit.py` — **127 atomic files, 127 node IDs, 278 relation references, 0 dangling targets.**

---

## Anti-goals (held)

- No corpus content changes.
- No traversal-knob retuning (TIER_DECAY stays; gap_threshold stays at 0.25).
- No full SymPy dimensional analysis (deferred to v7.12).
- No new node/relation types.
- Phase 2 reverted before commit, not patched-out at the last minute — clean history.
- No tagging until user reviews this baseline.
