# Phase 5 — Doc Drafts (waiting on Phase 3 numbers)

Placeholders `<NUM>`, `<KW>`, `<EDGES>` to be replaced after `logs/v7.12/eval/` lands. Expected per Phase 1 risk analysis: numeric `<NUM>` = 32, keyword `<KW>` = 4, edges/query `<EDGES>` ~233 (v7.11's "both"-direction average).

---

## docs/CHANGELOG.md — new entry at top

```markdown
## [7.12] — 2026-05-12

### Diagnostic-Led Simplification — remove the intent-aware direction machinery

v7.11 deferred an intent-classifier rewrite after two prompt-engineering iterations diverged in opposite directions. v7.12 stepped back and ran three Phase 0 diagnostics (`logs/v7.12/phase0a_natural_taxonomy.md`, `phase0b_distinguishability.md`, `phase0c_direction_value.md`) to decide architecturally rather than iterate on prompts.

**Findings:**
- Phase 0a: 82 queries cluster into 5 natural categories (numeric_computation 41.5% / conceptual_property 25.6% / mechanism_chain 15.9% / comparison_judgment 11.0% / failure_diagnosis 6.1%); no single category dominates.
- Phase 0b: phi4 forced-choice between defined category labels: 40/40 = **100% accuracy**. The model can distinguish; v7.11's "model unstable" diagnosis was incomplete — the prompt structure was the problem, not the model.
- Phase 0c: forward-only vs both-direction comparison across 10 queries spanning all 5 categories. Numeric correctness identical in both directions (4/4 either way). `forward ⊂ both` for every query's trace edge set. Forward never wins on correctness; only on edge count (115.3 vs 233.7 avg).

**Decision (per `logs/v7.12/phase1_decision.md`):** Outcome C — remove the intent-direction machinery. Direction selection adds no measurable correctness value on this corpus; the v7.11 effective behavior (everything → "both") is the right behavior, made explicit.

#### Removed
- **`reasoner.py:_analyze_query`** — `intent` field dropped from the analysis LLM JSON spec and from the result dict's safe-default. `_coerce_analysis` no longer normalizes intent. Net −43 lines.
- **`reasoner.py:ask`** — per-intent direction selection (`"both" if intent == "root_cause" else "forward"`) replaced with the literal `"both"`. Trace-callback's `intent` key dropped. The result dict's `"intent"` key kept as a stub (`"removed_in_v7.12"`) so historical eval JSONs continue to parse.
- **`reasoning/law_enforcer.py:enforce`** — `intent` positional parameter removed from public API. `_is_hardcoded_violation`'s Law 1 ("`causes` edges must originate from rank ≤ 1 nodes") is now unconditional; behaviorally equivalent to v7.11 since every query had `intent == "root_cause"`. Signature change is breaking for direct callers; the only caller (`reasoner.py:ask`) is updated.
- **`extraction/prompt_templates.py:get_reasoning_intent_prompt`** — method removed (had no callers).
- **`domain_prompts.json:reasoning.intent_analysis_prompt`** — key removed (was unused; reasoner used an inline prompt).
- **`tools/analyze_evaluation.py`** — `_intent_label()` helper, intent-distribution folder line, "Intent classified as:" per-question line, and the "every question classified as X intent" surprise-detection branch all removed. Historical v7.10/v7.11 JSONs still render.

#### Changed
- **`reasoner.py` module docstring** — rewritten for v7.12 to reflect simplification; intent extraction described as removed.
- **`reasoning/law_enforcer.py:_is_hardcoded_violation`** — Law 1 comment updated to record the v7.12 unconditional behavior.
- **`graph/compilation_cache.py`** module + `_compute_compilation_version` docstrings — drop the now-orphan `intent_analysis_prompt` reference.

#### Measurement against `logs/v7.11/BASELINE.md`

| Metric | v7.11 | v7.12 | Δ |
|---|---:|---:|---:|
| Numeric pass | 32/32 | **<NUM>/32** | <Δ> |
| Keyword pass | 4/6 | **<KW>/6** | <Δ> |
| Pass/fail transitions | n/a | **<TRANS>** | — |
| Edges per query (avg, all folders) | ~230 (math) / ~70 (FPGA) | **<EDGES>** | <Δ> |
| Intent distribution | 100% `root_cause` (collapsed) | **n/a — field stubbed** | machinery removed |
| Graph nodes / edges | 314 / 457 | 314 / 457 | 0 |

Expected per Phase 1 risk analysis: zero pass/fail change, unchanged edges/query — because v7.11's effective traversal direction was already `"both"` for every query.

#### Known follow-ups (v7.13 territory)
- MECH-Q4 cosmetic Final-Answer block — persists; needs synthesis-side post-processing or stronger prompt anti-example. Carried over again from v7.10/v7.11.
- Cleanup persistence (cold rebuild → 266/436 vs live 314/457) — known behavior, not v7.12 scope.
- SymPy full dimensional analysis — v7.11's tiered comparison stays.
- If a future corpus genuinely needs intent-aware direction selection, this rebuild is documented in `logs/v7.12/phase0a_natural_taxonomy.md` + `phase0b_distinguishability.md` as a starting point.
```

---

## docs/release notes.md — v7.12 section at top

```markdown
# v7.12 — Diagnostic-Led Simplification

**Release Date:** May 2026
**Theme:** Use Phase 0 evidence to decide whether the intent-aware direction machinery earns its keep. It doesn't. Remove it.

## Why This Release

v7.11 closed with the intent classifier as deferred work: two Phase 2 prompt-engineering passes diverged in opposite directions, both collapsing classification to a single label (`root_cause` in v1; `mechanism` in v2). The revert ([`logs/v7.11/phase2_revert.md`](../logs/v7.11/phase2_revert.md)) blamed the model. v7.12 stepped back and asked the prior question: even if the classifier worked, would direction selection help?

The natural way to find out: run diagnostics before iterating on prompts.

## What the diagnostics showed

**Phase 0a — Natural query taxonomy.** Read all 82 questions without consulting the v7.11 taxonomy. Grouped by what each query is *asking* (numeric compute, conceptual lookup, multi-hop trace, comparison/judgment, root-cause analysis). Result: 5 distinct behavioural categories, top category at 41.5% — no single category dominates. The corpus does have intent diversity.

**Phase 0b — phi4 forced-choice distinguishability.** Constructed 10 query pairs across category boundaries. For each query, asked phi4 to choose between the correct label and one decoy label, with crisp 1-sentence definitions. Order-swapped to control for position bias. Result: **40/40 correct (100%)**. phi4 CAN classify these categories — v7.11's model-blame diagnosis was incomplete; the v7.11 prompt structure (4 labels, no definitions, open-ended) was the problem.

**Phase 0c — Direction-selection value experiment.** Ran the same 10 queries twice via a temporary `KCQ_DIRECTION_OVERRIDE` env-var hook in `reasoner.py:ask`. Compared numeric correctness, edges traversed, and trace overlap.

- Numeric pass: 4/4 in both directions.
- Trace overlap: `forward ⊂ both` for every query. Forward direction is a strict subset of both-direction. The bidirectional walk only ADDS backward edges.
- Forward never wins on correctness. It wins 10/10 on edge count (115.3 vs 233.7 avg) with no correctness benefit.

## What this means

Per the criteria table in `logs/v7.12/phase1_decision.md`, the data lands on **Outcome C: remove the machinery.** The categories are real, the classifier could work, but direction selection doesn't pay rent on this corpus — `both` is universally fine for correctness, and v7.11 was already effectively running `both` everywhere (since every query collapsed to `root_cause`). v7.12 makes the universal `both` direction the actual code, not the accidental behavior.

## What was removed

- The `direction = "both" if intent == "root_cause" else "forward"` selector at [`reasoner.py:117`](../reasoner.py#L117) — replaced with the literal `"both"`.
- `intent` extraction from `_analyze_query` (the analysis LLM is now asked only for `functional_role` and `entities`).
- `intent` parameter from `LawEnforcer.enforce()` (and the `intent == "root_cause"` guard on Law 1, which becomes unconditional).
- `_intent_label()` and intent-distribution rendering in `tools/analyze_evaluation.py`.
- The unused `intent_analysis_prompt` in `domain_prompts.json` (added in v7.11 Phase 2; reverted with the rest of Phase 2 but its JSON key persisted; v7.12 cleans it up).
- `IRPrompts.get_reasoning_intent_prompt()` method (no callers).

`intent` field in per-question JSON output is kept as the literal stub `"removed_in_v7.12"`, so historical eval JSONs still parse and the analyzer doesn't break on v7.10/v7.11 outputs.

## What was deliberately kept

- `functional_role` extraction in `_analyze_query` — still drives entry-node role-bias scoring.
- `entities` extraction — still drives entry-node selection.
- Law 2 in `_is_hardcoded_violation` (aerospace × mechanical_logic confidence gate) — unaffected.
- The structured-laws path in law_enforcer — not intent-dependent.
- `intent` field in JSON output — stubbed, not deleted, for backward compat.

## Measurement

| Metric | v7.11 | v7.12 |
|---|---:|---:|
| Numeric pass | 32/32 | <NUM>/32 |
| Keyword pass | 4/6 | <KW>/6 |
| Edges/query (avg) | ~230 math / ~70 FPGA | <EDGES> |

Expected zero regression — Outcome C makes v7.11's effective behavior explicit. Any number that does move is a clue that something deeper changed.

## Why this isn't another v7.11 revert

v7.11's Phase 2 was a prompt-engineering iteration. v7.12 is an architectural simplification justified by an empirical diagnostic. The Phase 0c trace overlap finding (`forward ⊂ both` for every query) is the load-bearing evidence. If a future corpus reverses that — e.g., a corpus where forward and both walks produce disjoint useful edge sets — Outcome A or B becomes the right call and Phase 0a/Phase 0b's existing taxonomy + classifier-feasibility evidence can be cited to rebuild.

## Carryovers to v7.13

- MECH-Q4 cosmetic Final-Answer block (persists across all v7.10–v7.12 prompts; needs synthesis-side enforcement, not more prompt iteration).
- Cleanup persistence: cold rebuild produces 266/436; subsequent --keep-graph builds restore 314/457. Known behavior, documented in v7.11.
- Full SymPy dimensional analysis (recognizing `N = kg·m/s²` structurally). Tier 2 string-level comparison stays.
```

---

## docs/ROADMAP.md — v7.12 entry

Update the **Current release** header to v7.12, then add a `## v7.12 — Diagnostic-Led Simplification ✅ shipped` section, and update the v7.10 Carryovers section to mark intent-classifier rewrite as resolved (via removal, not implementation).

Specific edits:
- Line 4 (`**Current release:** v7.9`) → v7.12 with one-sentence summary.
- Add v7.12 section after v7.11.
- If there's an "Epistemic Schema Split" entry mentioning intent-aware traversal as a planned feature, update it to reflect that v7.12's Phase 0 evidence justifies NOT splitting (or rebuild from the v7.12 baseline if reopened).

---

## docs/development.md — update intent classification section

Currently at line 146:
> 1. `_analyze_query` — calls `phi4:14b` (fast model) for intent, entities, functional role. `_coerce_analysis` normalises intent to a string when phi4 returns it as a dict...

And line 148:
> 3. `graph_store.get_decayed_subgraph` — BFS with per-`bridge_tier` decay ... `direction` is "both" for `root_cause` intent (v7.10 — bidirectional union; backward for causes upstream, forward for related propagation like LIN-Q25's eigenvector → span edge), "forward" otherwise.

Replace both with v7.12 description:
> 1. `_analyze_query` — calls `phi4:14b` for **`functional_role` and `entities` only** (v7.12: intent extraction removed — Phase 0c showed direction selection adds no measurable value).
> 3. `graph_store.get_decayed_subgraph` — BFS with per-`bridge_tier` decay. `direction` is **always `"both"`** (v7.12 simplification per `logs/v7.12/phase1_decision.md`).

---

## docs/architecture_glossary.md — rewrite "Intent-Aware Traversal" entry (lines 112–117)

Replace with:

```markdown
**Bidirectional Traversal (v7.12)**
Before the graph walk, `phi4:14b` extracts entities and functional_role from the query. The BFS sweep is always bidirectional union (`direction="both"`). v7.10/v7.11 selected direction based on a classified `intent` label, but `logs/v7.12/phase0c_direction_value.md` showed forward-only and both-direction yield identical numeric correctness on this corpus while `forward ⊂ both` for every query's trace. The intent classifier was removed in v7.12 along with its direction-selection use; `functional_role` extraction stayed because it drives role-bias scoring during entry-node selection.
```

If there's a separate entry on "intent classification" elsewhere in the glossary, mark it as removed.

---

## Tag command (post user review)

```bash
git tag -a v7.12 -m "v7.12 — Diagnostic-Led Simplification (remove intent-direction machinery)"
```

DO NOT TAG before user reviews `logs/v7.12/BASELINE.md`.
