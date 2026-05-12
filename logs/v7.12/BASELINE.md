# v7.12 Baseline — Diagnostic-Led Simplification (Outcome C)

**Date:** 2026-05-12
**Reference:** [`logs/v7.11/BASELINE.md`](../v7.11/BASELINE.md) (32/32 numeric, 4/6 keyword, 314/457 graph).
**Graph state:** 314 nodes / 457 edges (same as v7.11 baseline state).
**Runtime:** 6 folders, 72 min 40 s wall time (18:43 → 19:56). 13 min faster than v7.11's 86 min — primarily because folder 0 (analytic_geometry) cached the build instead of repeating the v7.11 phase-0 cold rebuild.

---

## TL;DR

v7.12 ships **Outcome C** — removes the intent-aware direction-selection machinery. The decision was data-driven: Phase 0c showed forward direction never wins on correctness vs both-direction, while `forward ⊂ both` for every query's trace edges. v7.11's effective behaviour (everything → `"both"` because every query collapsed to `root_cause`) is now the explicit behaviour.

| Metric                          | v7.11   | v7.12   | Δ    |
|---------------------------------|--------:|--------:|-----:|
| **Numeric pass**                | 32/32   | **32/32** | 0   |
| **Keyword pass**                | 4/6     | **4/6**  | 0   |
| **Pass/fail transitions**       | n/a     | **0**    | —   |
| Unit-match: match               | 31/32   | **31/32** | 0   |
| Unit-match: mismatch            | 1/32    | 1/32    | 0   |
| Edges/query (analytic_geometry) | 308.7   | 309.3   | +0.6 |
| Edges/query (complex_analysis)  | 315.1   | 321.3   | +6.2 |
| Edges/query (fpga)              | 72.8    | 85.6    | +12.8 |
| Edges/query (geometry_and_topology) | 308.0 | 307.2  | −0.8 |
| Edges/query (linear_algebra)    | 314.6   | 317.0   | +2.4 |
| Edges/query (mechanics)         | 312.2   | 317.4   | +5.2 |
| Graph nodes / edges             | 314/457 | 314/457 | 0   |
| Intent distribution             | 100% root_cause | **n/a (field stubbed)** | — |

**Headline:** Zero pass/fail change; unit-match preserved at 31/32. Edges/query drifts up by a small amount in most folders (+0.6 to +12.8 — `fpga` is the largest mover). The drift is caused by phi4 returning a slightly different entity list when the analysis prompt drops the `intent` JSON field (see "Why edges/query moved" below). Synthesis is robust to that variation — same answers, slightly different traversal paths.

---

## What v7.12 actually shipped

| Phase | Item | Status |
|-------|------|--------|
| 0a | Natural query taxonomy from 82 queries (5 categories, top 41.5%) | ✅ Shipped. [phase0a_natural_taxonomy.md](phase0a_natural_taxonomy.md) |
| 0b | phi4 forced-choice distinguishability test (40/40 = 100%) | ✅ Shipped. [phase0b_distinguishability.md](phase0b_distinguishability.md), [phase0b_run.log](phase0b_run.log), [phase0b_results.json](phase0b_results.json) |
| 0c | Forward-only vs both-direction (10 queries) — forward never wins on correctness; forward ⊂ both for every trace | ✅ Shipped. [phase0c_direction_value.md](phase0c_direction_value.md), [phase0c/](phase0c/) |
| 1 | Outcome C selected per criteria table | ✅ Shipped. [phase1_decision.md](phase1_decision.md) |
| 2 | Implementation: remove intent extraction, direction selector, intent param from law_enforcer.enforce, unused prompt template method | ✅ Shipped. [phase2c_simplification_audit.md](phase2c_simplification_audit.md). −56 net lines across 6 source files. |
| 3 | 6-folder re-baseline | ✅ Shipped (this document). |
| 4a | MECH-Q4 cosmetic block prompt iteration | ⏭️ **Skipped.** v7.10 + v7.11 (×2) all attempted this; the empirical track record is that prompt iteration alone doesn't close this. Carried over to v7.13 with the recommended approach of synthesis-side post-processing. |
| 4b | gap_threshold sweep at 0.15 | ⏭️ **Skipped.** Justification was "if Outcome A or B narrowed traversal"; Outcome C did not narrow traversal (everything → "both" stayed), so the condition didn't apply. |
| 5 | Documentation + tag | 🟡 Docs drafted, awaiting user review before tagging v7.12. |

---

## Pass/fail transitions

**None.** All 32 numeric pass cases and all 4 keyword pass cases match v7.11 exactly.

In v7.10 → v7.11 there were 0 pass/fail transitions (v7.11 preserved v7.10's per-question verdicts on the reverted Phase 2). v7.11 → v7.12 also has 0 pass/fail transitions, but every single non-trivial question shows a small entry-node delta (see next section).

---

## Why edges/query moved despite "no behavioural change"

Phase 1 predicted edges/query would be unchanged because v7.11's effective direction was already `"both"` for every query. Reality: edges/query drifted in nearly every query (small for most, large for a few). **Not a regression** — answers are unchanged, numeric stays 32/32, zero pass/fail transitions — but a coupling worth attributing explicitly so future-me debugging "why did edges/query shift between v7.11 and v7.12" finds the cause here rather than reconstructing it.

**Attribution:** the v7.12 `_analyze_query` prompt dropped the `intent` field from the JSON spec it asks phi4 to fill in. The prompt structure changed from a 3-field spec (`intent`, `functional_role`, `entities`) to a 2-field spec (`functional_role`, `entities`). With phi4 at `temperature=0` this is *deterministic* but *prompt-sensitive*: the same query asked with a different JSON spec returns a slightly different entity list. Different entities → different vector retrieval ranking → different `entry_nodes` set → different BFS sweep → different edge count. Synthesis is robust to the variation, so correctness is preserved end-to-end.

**Observation per query-id:** of 72 questions, 71 show some entry-node delta (`+N added` / `−M removed`). Most are ±2–5 nodes. Five outliers:
- `fpga::TOPIC3-Q1`: 72 → 359 edges (+287 — different entry nodes opened math-domain bridges)
- `fpga::TOPIC8-Q1`: 70 → 237 (+167)
- `complex_analysis::CPLX-Q1`: 322 → 377 (+55)
- `linear_algebra::VEC-Q16`: 316 → 375 (+59)
- `fpga::TOPIC5-Q2`: 307 → 73 (−234 — different entries stayed within FPGA subdomain)

These swings net out to small per-folder drifts (+0.6 to +12.8 edges/query) and have no correctness impact. The synthesis layer absorbs entry-node variation in both directions: same final answer, slightly different traversal path.

**Implication for future analysis-prompt edits:** any change to `_analyze_query`'s JSON spec — adding a field, removing one, reordering — will perturb phi4's entity output deterministically but visibly. The coupling isn't a bug; it's a property of using an LLM as a structured-output parser. If a future sprint wants strict edge-count parity across an analysis-prompt edit, it has to leave the JSON spec shape unchanged and ignore the unused field rather than dropping it. v7.12 chose the cleaner code path (shorten the prompt to match the reduced data needs) over the strict-parity path; this trade-off is recorded here so it isn't re-derived as a surprise later.

---

## Unit-match distribution

| verdict                | v7.11 | v7.12 | examples |
|------------------------|---:|---:|----------|
| match                  | 31 | 31 | All 31 numeric questions except ANA-Q4. |
| mismatch               | 1  | 1  | ANA-Q4 (`units` vs `units²` — genuine dimensional difference, preserved as designed). |
| expected_missing       | 0  | 0  | — |
| extracted_missing      | 0  | 0  | — |

Identical to v7.11. SymPy tier-2 unit comparison is unchanged.

---

## Per-folder summary

| folder                   | v7.11 num | v7.12 num | v7.11 kw | v7.12 kw | v7.11 edges/q | v7.12 edges/q | Δ edges |
|--------------------------|:---:|:---:|:---:|:---:|---:|---:|---:|
| analytic_geometry        | 3/3 | 3/3 | — | — | 308.7 | 309.3 | +0.6 |
| complex_analysis         | 6/6 | 6/6 | — | — | 315.1 | 321.3 | +6.2 |
| fpga                     | 0/0 | 0/0 | 4/6 | 4/6 | 72.8  | 85.6  | +12.8 |
| geometry_and_topology    | 6/6 | 6/6 | — | — | 308.0 | 307.2 | −0.8 |
| linear_algebra           | 17/17 | 17/17 | — | — | 314.6 | 317.0 | +2.4 |
| mechanics                | 0/0 | 0/0 | — | — | 312.2 | 317.4 | +5.2 |

(Mechanics has 0 graded numeric questions because `dataset_v7/_meta/questions_mechanics.md` doesn't carry `> expected_value` rubric; answers are qualitative-graded only.)

---

## Architectural delta (v7.12 vs v7.11)

| File | Δ lines | What changed |
|---|---:|---|
| `reasoner.py` | −43 | direction selector + intent extraction removed; result dict's `"intent"` key kept as a literal stub (`"removed_in_v7.12"`) for backward-compat |
| `reasoning/law_enforcer.py` | −2 + signature change | `intent` parameter removed from `enforce()`; Law 1 unconditional |
| `tools/analyze_evaluation.py` | −23 | `_intent_label()`, "Intent distribution" line, "Intent classified as:" line, intent-related surprise detection all removed |
| `extraction/prompt_templates.py` | −7 | `get_reasoning_intent_prompt()` deleted (no callers) |
| `domain_prompts.json` | −1 | unused `reasoning.intent_analysis_prompt` key removed |
| `graph/compilation_cache.py` | docstring | reference to `intent_analysis_prompt` dropped from comments |
| `ui/chat_view.py` | −2 + guard | intent badge only renders for legacy values; v7.12 stub doesn't emit a chip; intro line updated to "bidirectional graph traversal" |

Net: `−56 lines` across 7 files (`git diff --shortstat`).

API surface change: `LawEnforcer.enforce()` signature is now `(nodes, edges, query, entry_node_ids=None)` — dropped the `intent` positional parameter. Only caller (`reasoner.py:ask`) is updated.

---

## Phase 0 diagnostic outputs (the load-bearing evidence)

| Phase | Question | Result | Decision input |
|---|---|---|---|
| 0a | Are there orthogonal natural query categories on this corpus? | **5 distinct, top at 41.5%** | ≥4 distinct, none dominant ✅ |
| 0b | Can phi4 distinguish them in forced-choice with 1-sentence defs? | **40/40 = 100%** | >70% threshold cleared ✅ |
| 0c | Does forward-only ever win on correctness vs both-direction? | **0/10** — forward ⊂ both for every trace; numeric pass identical | No correctness win → Outcome C ✅ |

The criteria-table row that landed:

| ≥4 distinct categories | Any phi4 accuracy | Forward never wins | → **Outcome C** |

No "ambiguous middle" — the values are unambiguously in zone for Outcome C. v7.11's prompt-iteration revert ([phase2_revert.md](../v7.11/phase2_revert.md)) was caused by absence of this diagnostic. v7.12 ran the diagnostic and the data made the architectural call without further prompt iteration.

---

## What v7.12 did NOT change

- **Synthesis prompt** — `domain_prompts.json:reasoning.synthesis_instructions` unchanged.
- **Traversal direction default behavior** — was already `"both"` for every query in v7.11 (because every query collapsed to `root_cause`). v7.12 just removes the now-dead branch and the classifier that fed it.
- **`gap_threshold`** — 0.25 stays. Phase 4b was conditioned on Outcome A/B narrowing traversal; Outcome C didn't, so the sweep wasn't justified.
- **TIER_DECAY** — same_subdomain=0.95, cross_subdomain=0.80, cross_pillar=0.65. Unchanged.
- **SymPy Tier-2 unit comparison** — Tier 1 Unicode + Tier 2 SymPy parse-and-simplify, both unchanged.
- **Graph state** — 314 nodes / 457 edges. Same as v7.11.
- **Cold-rebuild behavior** — still produces 266/436 transiently; --keep-graph link phases restore to 314/457. v7.11 documented this; no v7.12 changes.

---

## Linter / audit paranoia pass

- `tools/yaml_linter.py --dataset ./dataset_v7` — **135 passed / 0 failed.**
- `tools/corpus_audit.py` — **127 atomic files, 127 node IDs, 278 relation references, 0 dangling targets.**

Identical to v7.11.

---

## Carryovers to v7.13

The intent-classifier carryover from v7.11 is **closed via removal**, not implementation. Remaining carryovers:

- **MECH-Q4 cosmetic Final-Answer block.** Persists across v7.10–v7.12. Smoke-tested in this baseline: MECH-Q4 still emits `value: 0.85 unit: "dimensionless"` despite being a "what two physical quantities" qualitative question. Three prompt iterations have failed to close this. Next attempt should be **synthesis-side post-processing** (strip the YAML block if (a) the question text has no numeric tokens AND (b) the LLM emitted one anyway), not more prompt engineering.
- **Cleanup persistence.** Cold rebuild → 266/436 transiently; subsequent `--keep-graph` link phases UPSERT artifact nodes back into SQLite restoring 314/457. Documented in v7.11 as the canonical state. Possible v7.13 work: persist the merge decisions to a sidecar so cleanup state survives across link phases.
- **Full SymPy dimensional analysis** (recognize `N = kg·m/s²` structurally). v7.11's Tier 1 + Tier 2 string-level comparison stays.
- **Future intent-aware traversal.** If a future corpus reverses Phase 0c's `forward ⊂ both` invariant (e.g., a corpus where forward and both directions surface disjoint useful edge sets per intent category), the rebuild starting point is documented in `logs/v7.12/phase0[abc]_*.md`. The 5-category taxonomy and 100% phi4 classifier feasibility are durable; only the direction-mapping decision would need to be re-derived from new evidence.

---

## Anti-goals (held)

- ✅ No corpus content changes.
- ✅ No traversal-knob retuning (TIER_DECAY stays; gap_threshold stays at 0.25; Phase 4b sweep skipped).
- ✅ No new node/relation types.
- ✅ No SymPy full dimensional analysis.
- ✅ No "let's just try a sharper prompt" iteration. The decision was diagnostic-driven; the v7.11 Phase 2 revert is cited as precedent.
- ✅ The architectural decision happened *in* the sprint based on Phase 0 evidence, not pre-decided. (Outcome C was selected after Phase 0c results landed; Phase 1 decision document captures the criteria-table application.)
- 🟡 No tagging until user reviews this baseline.
