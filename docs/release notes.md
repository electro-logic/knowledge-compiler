# Release Notes: Knowledge Compiler

---

# v7.15 — December 2026 Revisit

**Release Date:** 18 December 2026
**Theme:** make the closed project runnable on current tools, re-measure it, and test one new idea: using the graph *on top of* RAG rather than in place of it.

## What's in the box

- **Runs on current tools.**
  - The setup is Ubuntu 26.04, Python 3.14 and LM Studio, configured with one `source lmstudio.env`. The Ollama setup still works.
  - Hosted extractors are supported: DeepSeek-V4.1-Flash-1214 and other OpenAI-compatible APIs, and Claude, including the batch API at half price.
  - Glossary extraction runs in parallel, about 1.65× faster with 2 LM Studio slots.
- **No-LLM quick start.** The [`dataset-v7-compiled`](https://github.com/electro-logic/knowledge-compiler/releases/tag/dataset-v7-compiled) release holds all 163 compiled artifacts. Unzip it into `data/`, and a build only links: 143 s including the 13 bundled questions.
- **Extractor evaluation.** Seven extractors were compared on one glossary. DeepSeek-V4.1-Flash-1214 was rated 90% correct for $0.03; phi-4, the v7 extractor, recovered none of the hand-written relations. See `logs/extractor-eval-2026-12/`.
- **RAG + graph hybrid** (`tools/hybrid_rag_graph.py`), compared with RAG and graph mode on 87 questions:

  | mode | scored (41) | blind review, mean 0–3 (DeepSeek / Fable / Gemini / Grok) |
  |---|---|---|
  | graph alone | 15 | 1.15 / 1.07 / 1.11 / 1.04 |
  | RAG | 36 | 2.87 / 2.80 / 2.87 / 2.65 |
  | **hybrid** | **38** | **2.93 / 2.87 / 2.91 / 2.74** |

  Per question, the hybrid beat RAG on 12 and lost 2 (p = 0.013). The gain is small and consistent; graph-only answers collapse with a model that obeys "use only the evidence". See `logs/hybrid-eval-2026-12/`.
- **Docs.**
  - The README explains the concepts in seven questions, with diagrams, real file excerpts and a FAQ.
  - `docs/REBUILD_SPEC.md` records the lessons and a plan for a rebuild.
  - `docs/FUTURE_IDEAS.md` covers an executable formula layer, a physics formula graph and product directions.
- **Corrections.** Two features the docs described never worked as built:
  - the build-time ontology validator, which hasn't been called since v6.3;
  - the per-claim provenance trace, which was never built.

  Both are now documented as such.
- **License:** MIT.

---

# v7.13 — Cross-Pillar Corpus Expansion

**Release Date:** May 2026
**Theme:** Add the architectural surface area for cross-pillar reasoning by introducing 3 new subdomains and authoring explicit bridge edges from the new content into existing FPGA, mechanics, and linear-algebra concepts. Also: two ingestion-loop optimizations (GPU residency check, per-term glossary cache) that surfaced as friction during the expansion work itself.

## Why this release

The v7.13-validation sprint (closing work, May 12) tested whether the knowledge graph adds value over baseline RAG on the existing 82-question benchmark. The headline result: on that corpus, the architecture is decorative — RAG matches or beats graph mode. The follow-up question naturally became *what would discriminate?* — and the honest answer was that the benchmark didn't include questions requiring composition across multiple pillars, because the corpus didn't have explicit cross-pillar bridges to exercise.

v7.13 fixes the **input side** of that question: it adds 22 atomic files across 3 new subdomains (quantum physics, nanoelectronics, biochemistry) plus a stable-equilibrium linear-algebra companion atomic, with **9 explicit cross-pillar bridge edges** wiring them together. The bridges are the architectural surface area that future cross-pillar test questions will exercise. v7.13 itself does not author those questions or rerun the comparison — that's deliberately a separate sprint, designed against the new corpus state.

## What's in the box

### 3 new subdomains, 22 new atomic files, 9 cross-pillar bridges

The new subdomains all sit in pre-reserved slots in the dataset taxonomy (with `07_biochemistry` newly documented under natural sciences):

- **`02_natural_sciences/04_quantum_physics/`** — 7 atomics covering wave functions, tunneling, uncertainty, confinement, the harmonic oscillator, particle-in-a-box, and Bohr's atom. Layer mostly mechanistic (some empirical for the foundational concepts). Bridges out to linear algebra (QHO implements stable state-space) and into nanoelectronics (tunneling, confinement) and biochemistry (atomic shells).
- **`02_natural_sciences/07_biochemistry/`** — 7 atomics covering enzymes, the ES complex, Michaelis-Menten kinetics, catalytic efficiency, saturation kinetics, the Hill equation, and competitive inhibition. Bridges into quantum physics (Bohr → enzyme) and into linear algebra (MM kinetics implements stable state-space) and into FPGA (MM kinetics is the stable-equilibrium analog of the unstable latch loop).
- **`03_applied_sciences/02_electrical_engineering/05_nanoelectronics/`** — 7 atomics covering MOSFET threshold voltage, transconductance, gate-oxide tunneling, subthreshold operation, near-threshold computing, FinFET geometry, and DIBL. Bridges into quantum physics (V_T depends on confinement; oxide tunneling implements quantum tunneling) and into FPGA (near-threshold computing causes regen-loop degradation).

The **10 bridge edges** form a small but topologically rich subgraph: from quantum physics down to nanoelectronics device physics, across to FPGA digital logic, sideways into mechanics via the inverted pendulum, and into the linear-algebra state-space framework that subsumes both stable and unstable variants. 6 of the 10 are strictly cross-pillar (different pillar prefix in the node ID); the remaining 4 are cross-subdomain (same pillar, different subdomain) — both tiers are tagged accordingly by the bridge-tier compiler at link time, and both surface as bridge-aware traversal targets at query time. Future cross-pillar questions like "the latch's metastable dynamics are analogous to which mechanics system, and what enzyme-kinetic system shares the same eigenvalue structure with sign flipped?" become askable because these bridges exist in the graph.

The **schema-cascade machinery** handled this cleanly: each new subdomain extends its parent pillar's schema via `extends`, the pillar taxonomy was updated to add the new domain identifiers (`quantum_physics`, `biochemistry`, `nanoelectronics`), and the existing 15-relation enum (no `analog_of`/`instance_of`/`governed_by`) was sufficient with `similar_to` for analogs and `implements` for instance-of relationships.

### Per-term glossary cache (ingestion-loop optimization)

The previous compilation cache invalidated at the file level. Adding one line to a 30-term glossary changed the file hash, missed the cache, and triggered LLM re-extraction of all 30 terms — typically 5-10 minutes per glossary, longer if the model was partially CPU-offloaded. v7.13 introduces a parallel per-term cache: each `**Term**: definition` line is hashed independently, only changed terms re-extract, unchanged terms reuse their cached IRBatch directly.

The first run of a modified glossary still pays the full cost (the per-term cache has to be populated by extracting every term). Every subsequent single-line edit costs ~3-5 sec instead of 5-10 min. The cache is backed by a `{glossary_stem}.terms.json` artifact alongside the existing `.kir.json`; the existing whole-file artifact is still written so the link phase consumes a single combined IRBatch.

This optimization was prompted by the v7.13 corpus-expansion sprint itself: the 3 glossary edits that came with the playground sprint cost ~30+ minutes of LLM re-extraction during a single relink. The performance findings were documented in [`docs/performances.md`](performances.md) before the fix landed; the fix addresses the dominant cost (#1 in that document's cost ranking).

### GPU residency check (pre-flight diagnostic)

When another GPU application held VRAM during a Knowledge Compiler relink, Ollama would silently load `phi4:14b` with only 39% of its weights on GPU and 61% on CPU. Inference ran 5-10× slower with no user-visible signal in the existing logs. v7.13 adds a pre-flight check (`llm_client.check_ollama_gpu_residency`) that warm-loads the named models, queries Ollama's `/api/ps`, and prominently warns when any model lands at < 99% on GPU. The warning fires before the heavy ingestion phase, giving the user the option to abort and free VRAM rather than discover the problem an hour into a 30-minute job.

The check is wired into `main.py` and runs whenever an ingestion or query phase is about to start. It probes the extraction model and the reasoning model (skipping the embedding model, which is small enough to almost always fit). The threshold is informed by Ollama's behavior: even fully-resident models occasionally report 99.5% rather than exactly 100% due to small overhead-table allocations on the CPU side.

### Side-by-side review tooling

`tools/side_by_side_review.py` pairs graph-mode and RAG-mode answers per question into a single markdown file per benchmark folder, with metadata blocks (pass/fail, scoring method, latency, edges used, retrieved-atomic IDs) for each side. Used during the v7.13-validation manual review where the comparison surfaced 2 questions on which the modes diverged. Output lives at `logs/v7.13_validation/side_by_side/` with an index file.

## Carryovers (not in this release)

- **No new test questions.** The corpus expansion adds the bridges; question authoring against the new bridges is a separate design exercise.
- **No re-run of the v7.13-validation comparison** against the expanded corpus. That's a different question with different framing — the v7.13-validation comparison answered "does the architecture earn its keep on the existing benchmark", and the answer stands. Whether it earns its keep on a future cross-pillar benchmark is a downstream question.
- **No additional ingestion-loop optimizations** beyond the per-term cache and GPU check. Several O(N²) patterns and per-file Qdrant transactions are documented in [`docs/performances.md`](performances.md) but not addressed in this release. They're not currently the dominant cost; they will become dominant if the corpus grows past ~500 atomics.

## Numbers

| Metric | Pre-v7.13 | Post-v7.13 |
|---|---:|---:|
| Atomic files | 130 | **152** |
| Glossaries | 8 | **11** |
| Subdomains with content | 6 | **9** |
| Cross-domain bridge edges (cross_pillar + cross_subdomain) | ~5 | **~15** (10 new) |
| Linter pass rate | 138/138 | **163/163** |
| Dangling targets | 0 | **0** |
| Graph nodes after relink | 376 | **464** |
| Graph edges after relink | 554 | **674** |

---

# v7.12 — Diagnostic-Led Simplification

**Release Date:** May 2026
**Theme:** Use Phase 0 evidence to decide whether the intent-aware direction machinery earns its keep. It doesn't. Remove it.

## Why This Release

v7.11 closed with the intent classifier as deferred work: two Phase 2 prompt-engineering passes diverged in opposite directions, both collapsing classification to a single label (`root_cause` in v1; `mechanism` in v2). The revert ([`logs/v7.11/phase2_revert.md`](../logs/v7.11/phase2_revert.md)) blamed the model. v7.12 stepped back and asked the prior question: even if the classifier worked, would direction selection help?

The natural way to find out: run diagnostics before iterating on prompts a third time.

## What the diagnostics showed

**Phase 0a — Natural query taxonomy.** Read all 82 questions without consulting v7.11's taxonomy. Grouped each query by what it's *asking* (numeric compute, conceptual lookup, multi-hop trace, comparison/judgment, root-cause analysis). Result: 5 distinct behavioural categories, top category at 41.5% — no single category dominates. The corpus does have intent diversity.

**Phase 0b — phi4 forced-choice distinguishability.** Constructed 10 query pairs across category boundaries. For each query, asked phi4 to choose between the correct label and one decoy label, with crisp 1-sentence definitions per label. Order-swapped (GT-as-A then GT-as-B) to control for position bias. Result: **40/40 correct (100%)**.

This updates v7.11's institutional understanding. The v7.11 Phase 2 revert was correct *as an action* — the prompt-engineering iteration was unproductive — but the diagnosis ("the model can't make these distinctions") was incomplete. phi4 *is* capable of these distinctions; v7.11's prompt structure (4 labels, no definitions, open-ended classification) was the limitation. The actionable lesson for future sprints: any phi4 classification work (entity disambiguation, query routing, anything that needs the small model to choose among labels) should pattern off Phase 0b's structure — crisp 1-sentence definitions per label, forced choice between a small candidate set — not v7.11's open-ended freeform.

**Phase 0c — Direction-selection value experiment.** Ran 10 queries (4 numeric + 2 conceptual + 2 mechanism + 1 failure + 1 comparison) twice via a temporary `KCQ_DIRECTION_OVERRIDE` env-var hook at `reasoner.py:ask`. Compared:

- Numeric correctness: 4/4 pass in both directions.
- Trace overlap: **`forward ⊂ both` for every query.** The bidirectional walk ADDS backward edges; it never replaces or substitutes. There is no query where forward-only surfaces an edge that both misses.
- Forward never wins on correctness. It wins 10/10 on edge count (115.3 vs 233.7 avg) with no correctness benefit.

## What this means

Per the criteria table in [`logs/v7.12/phase1_decision.md`](../logs/v7.12/phase1_decision.md), the data lands on **Outcome C: remove the machinery.** Note the framing: this is not "we removed it because we couldn't build it." Phase 0b showed the classifier could work. Phase 0c showed that *even with a working classifier*, the direction-selection machinery doesn't earn its keep on this corpus — `both` is universally fine for correctness, and v7.11 was already effectively running `both` everywhere (since every query collapsed to `root_cause`). v7.12 makes the universal `both` direction the actual code, not the accidental behaviour. The option to add intent-aware traversal in the future stays open; what's removed is the dead-code path that wasn't earning its keep today.

## What was removed

- The `direction = "both" if intent == "root_cause" else "forward"` selector at [`reasoner.py:117`](../reasoner.py) — replaced with the literal `"both"`.
- `intent` extraction from `_analyze_query` (the analysis LLM is now asked only for `functional_role` and `entities`).
- `intent` parameter from `LawEnforcer.enforce()` (and the `intent == "root_cause"` guard on Law 1, which becomes unconditional — behaviorally equivalent since every v7.11 query was `root_cause`).
- `_intent_label()` and intent-distribution rendering in `tools/analyze_evaluation.py`.
- The unused `intent_analysis_prompt` in `domain_prompts.json` (added in v7.11 Phase 2; the JSON key persisted through the revert but no code path reads it).
- `IRPrompts.get_reasoning_intent_prompt()` method (no callers).
- Intent badge in `ui/chat_view.py` for v7.12+ traces (legacy v7.10/v7.11 trace badges still render).

`intent` field in per-question JSON output is kept as the literal stub `"removed_in_v7.12"`, so historical eval JSONs still parse through the analyzer and the diff between v7.10/v7.11/v7.12 reports is the literal string change rather than a missing key.

## What was deliberately kept

- `functional_role` extraction in `_analyze_query` — still drives entry-node role-bias scoring.
- `entities` extraction — still drives entry-node selection.
- Law 2 in `_is_hardcoded_violation` (aerospace × mechanical_logic confidence gate) — unaffected.
- The structured-laws path in `law_enforcer` — not intent-dependent.

## Measurement

| Metric | v7.11 | v7.12 |
|---|---:|---:|
| Numeric pass | 32/32 | **32/32** |
| Keyword pass | 4/6 | **4/6** |
| Pass/fail transitions | n/a | **0** |
| Edges/query (math folders avg) | ~312 | ~314 |
| Edges/query (fpga) | 72.8 | 85.6 |
| Graph state | 314/457 | 314/457 |

Zero pass/fail change, expected per Phase 1's risk model. Edges/query drifts up slightly across most folders — caused by phi4 returning a different (still deterministic) entity list when the `_analyze_query` prompt drops the `intent` field. Synthesis is robust to that variation. See [`logs/v7.12/BASELINE.md`](../logs/v7.12/BASELINE.md) §"Why edges/query moved" for the per-query entry-node delta table.

## Why this isn't another v7.11 revert

v7.11's Phase 2 was prompt-engineering iteration without diagnostics. Iterations 1 and 2 disagreed on which way to collapse; the revert was a coin-flip. v7.12 ran the diagnostics first, and the data unanimously pointed to Outcome C. The Phase 0c trace-overlap finding (`forward ⊂ both` for every query) is load-bearing — it's not a "the LLM didn't follow the rule today" observation, it's a structural property of how the two directions interact on this graph.

If a future corpus reverses that — e.g., a corpus where forward and both walks produce disjoint useful edge sets — Outcome A or B becomes the right call, and Phase 0a/Phase 0b's existing artifacts (taxonomy + classifier-feasibility evidence) are a documented starting point for the rebuild.

## Carryovers to v7.13

- **MECH-Q4 cosmetic Final-Answer block.** Persistent across v7.10/v7.11(×2)/v7.12. Smoke-tested in this baseline: still emits `value: 0.85 unit: "dimensionless"` on a qualitative "what two physical quantities" question. Prompt iteration is empirically dead-end on this. Next attempt: synthesis-side post-processing.
- **Cleanup persistence**: cold rebuild produces 266/436; `--keep-graph` link phases restore 314/457. Known behaviour documented in v7.11.
- **Full SymPy dimensional analysis** (recognise `N = kg·m/s²` structurally). Tier 1 + Tier 2 string-level comparison stays.

---

# v7.10 — Carryover Cleanup Sprint

**Release Date:** May 2026
**Theme:** Close out the carryover items from v7.8 and v7.9. The LIN-Q25 directionality fix is the architectural centerpiece: v7.9's intent-comparison fix correctly worked the comparison but wrongly limited root_cause queries to backward-only BFS, dropping the forward edges (e.g. eigenvector → span) that some "shape-of-X" questions genuinely need.

## Why This Release

The v7.9 baseline left three known-good debts:

1. **LIN-Q25 numeric regression.** v7.9's Phase 0 intent-fix made `intent == "root_cause"` evaluate True for the first time. With every corpus query classified as `root_cause` by phi4, this routed the entire eval through backward-only BFS. The eigenvector → span forward edge that LIN-Q25 needs to distinguish the eigenvector's image (0-dim) from its span (1-dim) was unreachable. v7.10 replaces backward-only with bidirectional union for root_cause queries.

2. **GEO-Q3 prompt-follow flake.** v7.8's structured-block contract required `### Final Answer` as a parser anchor, but the LLM intermittently dropped the header — the YAML block was valid, just unreachable. Strengthening rule 6 with explicit "header mandatory and verbatim" language eliminated the flake.

3. **52-minute glossary recompile cost.** v7.8's domain_prompts.json edit invalidated `compilation_version` (which hashed the entire file) and forced a full non-deterministic recompile. v7.10 narrows the cache key to extraction-side inputs only, so subsequent synthesis-prompt iterations stay cache-hot.

## What Shipped

**Phase 1 — Narrower cache key** (`graph/compilation_cache.py:_compute_compilation_version`). Hashes `domain_prompts.json` with the `reasoning` subtree removed, plus `ir/schema.py`. Synthesis-prompt edits (`reasoning.synthesis_instructions`, `reasoning.intent_analysis_prompt`) no longer invalidate compiled artifacts. One-time recompile cost lands during the first v7.10 build (the hash shape changed); subsequent v7.10+ synthesis edits run cache-hot.

**Phase 2 — Synthesis prompt sharpening** (`domain_prompts.json`):
- Rule 6e: `### Final Answer` header is MANDATORY AND VERBATIM on its own line. Closes the GEO-Q3 case-2 flake.
- Added a qualitative worked example (no block) and an anti-pattern example (bare YAML without header) to anchor rule 6c.

**Phase 3 — Directionality fix** (`reasoner.py:110`). `direction = "both" if intent == "root_cause" else "forward"`. Root_cause queries now get bidirectional union (backward for causes upstream, forward for related propagation downstream); other intents default to forward-only. Restores the v7.8 traversal effectiveness with the safety net of forward-only as the new non-root_cause default.

**Phase 4 — expected_unit validation, WARN-only** (`tools/_score_helpers.py`, `cli/query_runner.py`, `tools/rescore_evaluation.py`, `tools/analyze_evaluation.py`, `ui/review_view.py`). `score_numeric` now returns a 5-tuple with `unit_match` ∈ `{match, mismatch, expected_missing, extracted_missing}`. String equality after `.strip().lower()`; never blocks pass/fail. Analyzer + UI surface it. Question rubric: SUP-VEC7 backfilled (31/32 questions already had `expected_unit`).

**Phase 5 — Build hygiene.** `main.py:138` argparse help: `Will be removed in v7.8.0.` → `Slated for removal in v8.0.` Matches docs already updated in the pre-v7.10 polish sprint.

## Headline Numbers

Measured against `logs/v7.9/BASELINE.md` (30/32 numeric, 5/6 keyword, 314 nodes / 457 edges):

| Metric | v7.9 | v7.10 |
|---|---|---|
| Numeric pass | 30/32 (94%) | **32/32 (100%)** |
| Keyword pass | 5/6 (83%) | 4/6 (67%) |
| **Aggregate** | **35/38 (92%)** | **36/38 (95%)** |
| GEO-Q3 | FAIL (ev=30.0) | **PASS (ev=5.0)** |
| LIN-Q25 | FAIL (ev=1.0) | **PASS (ev=0.0)** |
| VEC-Q21 | PASS | FAIL (predicted) |
| Math edges/query | ~250 | ~310 (+25%) |
| FPGA edges/query | 40 | 79 (bidirectional restoration) |
| Graph integrity | 314 / 457 | 314 / 457 (unchanged) |

Three pass/fail transitions — full table and per-folder breakdown in `logs/v7.10/BASELINE.md`. VEC-Q21 was flagged in Phase 0 as a predicted regression (v7.9's backward-only side effect had accidentally lifted the "theta" keyword into the answer text); its v7.10 FAIL returns the keyword baseline to its v7.8-era state.

## What This Costs

**One-time recompile.** Phase 1's hash-algorithm change made the v7.10 first build re-extract all non-deterministic artifacts — ~52 min wall time, absorbed during Phase 2c's canary leg. Every subsequent v7.10+ build (synthesis edits or not) runs cache-hot.

## What Didn't Need To Land

- **No corpus content changes.** Atomic files untouched.
- **No traversal-knob retuning.** `TIER_DECAY = {0.95, 0.80, 0.65}` and `gap_threshold = 0.25` stay.
- **No SymPy unit algebra.** v7.10 ships with string-equality only. "units" vs "units²", "m\*\*3" vs "m³", "N" vs "newton" are flagged as mismatches but pass on value.
- **No CHANGELOG historical corrections.** Committed v7.8.0 references in old CHANGELOG entries stay.
- **No intent-taxonomy redesign.** All 81 queries classify as root_cause; this is a finding for v7.11, not v7.10 scope.

## Known follow-ups for v7.11

- **MECH-Q4 cosmetic block.** Phase 2b's qualitative-block suppression only partially anchored; MECH-Q4 still emits a junk block (`value: 1.0`). No scoring impact; one more prompt iteration should close it.
- **SymPy unit algebra.** The two v7.10 unit-mismatches ("units²" / "m³") would resolve under dimensional-equivalence comparison.
- **Intent classifier always returns root_cause.** The four-way taxonomy is doing no traversal work on this corpus. Either sharpen the intent prompt or collapse the taxonomy. Informs the v7.11 Epistemic Schema Split.
- **gap_threshold sweep to 0.15.** Not run in v7.10; math edges/query of ~310 is still in budget. If we want trimming, sweep first; otherwise defer.

## What's Next

**v7.11 — Epistemic Schema Split** picks up the v7.10 findings (intent classifier behavior, MECH-Q4 prompt sharpening, SymPy unit algebra) alongside its main scope.

---

# v7.9 — Bridge-Aware Traversal

**Release Date:** May 2026
**Theme:** Close the v7.7-baseline-diagnosed traversal-layer over-traversal problems. Replace the hardcoded entry-node cap with adaptive selection, the uniform BFS decay with bridge-tier-aware decay, and fix the intent-dict comparison bug that was silently disabling backward-BFS. Measured against v7.8's now-clean extraction baseline.

## Why This Release

The v7.7 baseline measurement found three traversal defects that v7.8's synthesis fix couldn't address:

1. **Hardcoded `[:10]` entry-node cap** in `reasoning/traversal.py:get_entry_nodes`. The cap was applied to every query regardless of score distribution. Math/physics hub queries pulled the same popular nodes (sine, cosine, force, acceleration) into the top 10 with tightly-clustered scores; FPGA queries had top 1-3 dominating with sharp drop-offs. Fixed `[:10]` was the worst of both — under-traversing FPGA, over-traversing math.

2. **Uniform BFS decay `0.9^depth`** in `graph/sqlite_store.py:get_decayed_subgraph`. A same-subdomain step ("deeper into linear algebra") and a cross-pillar step ("from sine_function to inclined_plane") propagated at the same rate, even though their semantic distance from the query is very different. The v7.8 GEO-Q3 trace showed the consequence: a sine-function geometry question whose top edges were Newton's-law / force / acceleration — physics edges with no business in pure geometry.

3. **Intent-dict comparison bug at reasoner.py:110**: `direction = "backward" if intent == "root_cause" else "both"`. phi4 returns intent as a dict whose key is the label (`{"root_cause": "..."}`), not as a string. The comparison was always False, so every query took the bidirectional BFS branch — exactly the over-traversal the structure was trying to narrow.

## What Shipped

**Phase 0 — Intent-coercion fix** (`reasoner.py:_coerce_analysis`). Phase 0a diagnostic captured the actual dict shape from phi4; Phase 0b coerced the dict to its first-key string at the source. Downstream comparisons work unchanged. cli/query_runner.py already had the same coercion for its JSON report path; the two normalizations are now consistent.

**Phase 2 — Adaptive entry-node selection** (`reasoning/traversal.py:_select_entry_nodes`). Keeps every candidate whose score is within `gap_threshold=0.25` of the top score, bounded by `min_keep=3` / `max_keep=15`. FPGA queries with sharp score drop-offs narrow to 3-7 anchors; math queries with tight clusters can keep up to 15. The previous fixed `[:10]` slice is gone.

**Phase 3 — Bridge-tier-aware BFS decay** (`reasoning/traversal.py:TIER_DECAY`, `graph/sqlite_store.py:get_decayed_subgraph` `decay_by_tier` parameter). Per-edge decay lookup by `bridge_tier`:

| Tier | Decay | Weight at depth 4 |
|---|---|---|
| same_subdomain | 0.95 | 0.815 (was 0.66) |
| cross_subdomain | 0.80 | 0.41 |
| cross_pillar | 0.65 | **0.18** (was 0.66 — 73% suppression) |

The BRG-Q1 sine→inclined-plane bridge (weight 0.807) stays well above 0.5 at depth 1-2 even with `cross_pillar=0.65`, so cross-domain composition survives where the query needs it.

## Headline Numbers

Measured against `logs/v7.8/BASELINE.md` (v7.8: 31/32 numeric, 4/6 keyword):

| Metric | v7.8 | v7.9 |
|---|---|---|
| Numeric pass | 31/32 (97%) | 30/32 (94%) |
| Keyword pass | 4/6 (67%) | 5/6 (83%) |
| **Aggregate** | **35/38 (92%)** | **35/38 (92%)** |
| BRG-Q1 cross-pillar bridge | 49.0 ✅ | 49.0 ✅ |
| GEO-Q3 top edges | Newton's law | sine/cosine/tangent |
| Math edges/query | ~310 | ~250 (−17 to −28%) |
| FPGA edges/query | 155 | 40 (−74%) |
| Cross-pillar fire rate | 2.9-3.4% | 2.1-3.3% |

Aggregate pass rate is flat (35/38 both runs), but the case-shuffle is significant: VEC-Q21 recovered as a keyword pass, GEO-Q3 became a flaky case-2 (right answer, occasionally dropped YAML header), and the v7.7-diagnosed math-trace contamination is gone. The reasoning improvements are concrete and measurable; the numeric −1 is on a known flaky case already queued for v7.10 prompt-follow refinement.

## What This Costs

**No glossary recompile cost.** Unlike v7.8 (which edited `domain_prompts.json`), v7.9 only touches `reasoner.py`, `reasoning/traversal.py`, and `graph/sqlite_store.py` — none of which are in the `compilation_version` hash. The glossary cache stays hot across the v7.8 → v7.9 transition. Total wall-clock for the 4-eval sprint (sanity + phase2 + combined) was ~106 min, all cache-hot.

## What Didn't Need To Land

- **No synthesis prompt changes.** Rule 6 of `domain_prompts.json` is unchanged from v7.8. GEO-Q3's flaky header is queued for v7.10 prompt-follow refinement.
- **No corpus changes.** Atomic .md files untouched; graph state 314 nodes / 457 edges unchanged from v7.8.
- **No graph store schema changes.** Uses the existing `bridge_tier` column added in v7.6.2.
- **No new edge or relation types.**
- **No consensus weight tuning.** The 60/40 consensus/similarity split stays — adjusting it now would confound with the Phase 2/3 measurements.
- **No deterministic glossary loader.** Originally bundled with v7.7 traversal scope; pushed to its own future sprint.

## Known follow-ups for v7.10

- **GEO-Q3 case-2 flake**: synthesis LLM intermittently drops the `### Final Answer` header. The answer body contains `value: 5.0` every time; the parser anchor misses when the header is missing. Two viable fixes: strengthen rule 6 of `domain_prompts.json` with stronger few-shot anchoring, OR relax the parser to accept yaml blocks without the header. The first is safer.
- **LIN-Q25 directionality regression**: Kernel Geometry Check answers wrongly because Phase 0's backward-BFS removed an edge the v7.8 bidirectional sweep was using. The intent classifier should distinguish "what is the shape of X" (needs both directions) from "why does X happen" (backward).
- **Math edges/query still ~250** (target was 150-220). The `gap_threshold=0.25` parameter could be tightened to 0.15 — one round of sweep is allowed per the v7.9 plan, deferred to v7.10 so v7.9 ships with the conservative parameter.

## What's Next

**v7.10**: pick up GEO-Q3 prompt-follow, LIN-Q25 directionality, optional gap_threshold tuning, plus the v7.8 carryovers (mechanics rule 6 sharpening for qualitative questions, SymPy unit normalization on `extracted_unit`, narrower cache key so reasoning-side edits stop invalidating the glossary cache).

---

# v7.8 — Structured Final Answer Block

**Release Date:** May 2026
**Theme:** Close the v7.7-baseline-revealed extraction-artifact gap by making the synthesis output deterministically machine-extractable. Sharpens the measurement basis for everything that follows. Obsoletes the v6.10 "Skip all extraction artifacts" bulk action.

## Why This Release

The v7.7 baseline measurement (`logs/v7.7_baseline/EVALUATION.md`, 11/32 numeric pass) wasn't really measuring the engine — it was measuring the scorer's regex. The smoking gun was ANA-Q1: the synthesis answer ended with "**Answer:** The Euclidean distance between the points (1, 2) and (4, 6) is 5 units," but the scorer's whole-answer regex matched the FIRST signed number, which was the `1` in `(1, 2)`. Expected 5.0, extracted 1.0, marked FAIL. The per-folder breakdown showed this pattern accounted for **21 of 32 numeric FAILs** — about 65% of the "failures" weren't reasoning errors at all.

Two compounding problems:

1. **The synthesis output had no machine-readable answer marker.** The LLM was free to put the answer anywhere — at the end of the prose, in a `**Answer:**` line, embedded mid-paragraph — and the scorer had to guess.
2. **The scoring code was duplicated.** `cli/query_runner.py` had a one-pattern regex extractor; `tools/rescore_evaluation.py` had a smarter marker-then-regex chain. Only the rescore tool understood markers. The live `--report-json` path never invoked them.

v7.8 fixes both at once. The synthesis LLM is now contractually required to emit a fenced YAML block at the end of any numeric answer; the parser reads `value` directly. The two scoring paths now import from a single `tools/_score_helpers.py`, so they can never drift again.

## What Shipped

**`domain_prompts.json` rule 6 — FINAL ANSWER BLOCK.** A new entry in `reasoning.synthesis_instructions` requires:

````markdown
### Final Answer
```yaml
value: 49.0
unit: "N"
```
````

`value` is a bare float (not a string, not "approximately 49"). `unit` is a SymPy-parseable string matching the corpus `si_unit` convention (`"N"`, `"m/s**2"`, `""` for dimensionless). Qualitative questions omit the block.

**`tools/_score_helpers.py` — shared 4-path scoring chain.** `yaml_block → yaml_malformed → marker → regex → no_match`. `yaml_block` is preferred; `yaml_malformed` is surfaced explicitly (does NOT silently fall through to regex) so prompt-iteration candidates are visible in the analyzer. `marker` and `regex` are kept for pre-v7.8 JSONs that lack the structured block.

**`cli/query_runner.py` uses the shared helper at write time.** v7.8+ JSONs come out with `scoring_method: yaml_block`, `extracted_value: <float>`, `extracted_unit: "<string>"`, `passes_numeric_check: <bool>` directly — `rescore_evaluation.py` is no longer needed for fresh runs.

**`tools/strip_extraction_patterns.py` — one-shot migration.** Mandatory `--dry-run` flag (dry-run discipline from the v7.6.6 sweep_context_scope lesson). Removed 38 `> extraction_pattern: ...` lines from `_meta/questions*.md` and 37 `extraction_pattern` keys from `test_matrix*.json`. The parser no longer reads them; keeping them would let stale patterns silently re-introduce the v7.7 coordinate-echo artifact.

**`tools/analyze_evaluation.py` surfaces the new fields.** Per-folder section header includes a `Scoring methods (numeric):` line so the yaml_block / yaml_malformed / regex distribution is visible at a glance; per-question result block shows `extracted_unit` when present. Auto-init header reads the version label from the parent directory (`logs/v7.8/EVALUATION.md` → "# v7.8 Evaluation") instead of hard-coding "v7.7 Baseline".

**`ui/review_view.py` binds the new fields.** The Extracted metric now shows `<value> <unit>` with the scoring method as a tooltip.

**Docs updated.** `docs/dataset.md` Benchmark Question Format section has a new "Synthesis Contract" subsection. `docs/development.md §9` documents the 4-path scoring chain and the shared `_score_helpers.py` source of truth.

**Stale review state archived.** `logs/v7.7_baseline/manual_reviews.json` is renamed to `manual_reviews_pre_v7_8.json.bak` — the keys are derived from answer text that changes after v7.8 ships, and the Web UI would mis-display them against the new JSONs.

## What This Costs

**One-time glossary recompile, ~45 min on this corpus.** Editing `domain_prompts.json` invalidates the `compilation_version` hash in `graph/compilation_cache.py` (which is the SHA-256 of the full prompt file plus `ir/schema.py`), and that forces every glossary scope to re-extract on the first v7.8 run. ~5-6 min per scope × 8 scopes. The cost amortises across all subsequent runs — the cache is sticky at the new hash until the next prompt edit.

A narrower cache key (hashing only the `extraction` section, not `reasoning`) was considered and deferred. It's a cleaner long-term fix but a bigger change than v7.8's scope warrants.

## What Didn't Need To Land

**No traversal, reasoner, or graph-store changes.** v7.7's bridge-aware traversal is still planned (not yet shipped); perturbing it here would conflate two changes in the next measurement.

**No corpus content changes.** No atomic .md edits, no new questions, no new domains.

**No SymPy unit normalization.** Unit comparison is string equality this sprint. Real unit-aware comparison (so `49.0 N` matches `49.0 newton`) is v7.10 territory.

**Web UI v6.10's "Skip all extraction artifacts" bulk action is obsoleted.** It existed to clear ~25% of the baseline's auto-FAILs that were actually correct answers. v7.8 eliminates the failure mode at its source — there's nothing to bulk-skip anymore.

## What's Next

**v7.7 (the actual release).** Bridge-aware traversal, the bridge-tier consumer that the v7.6.5 bridge-tier producer was prepared for, plus the deterministic glossary loader. Numbering note: v7.8 landed in front of v7.7 because the synthesis-prompt fix was independent and lower-risk than the traversal change, and the v7.7 baseline measurement made the case for it inescapable. The corpus-expansion slot previously labelled v7.8 (linear algebra extension, complex analysis batch, etc.) needs renumbering — flagged for the user.

**v7.10 (eventual).** SymPy unit normalization on top of the YAML block's `unit` field, plus residual case-4 failures from the v7.8 baseline (right value, wrong unit).

---

# Web UI v6.9 — Manual Review Tab

**Release Date:** May 2026
**Theme:** Make the qualitative review of the v7.7 baseline tractable. Pure UI sprint. Engine, traversal, reasoner, and data-layer code are unchanged.

## Why This Release

v7.7's evaluation produced 82 questions across 6 raw JSONs in `logs/v7.7_baseline/raw/`. The auto-scorer's numeric pass-rate is informative but insufficient — many "failures" turn out to be extraction artifacts (the regex grabbed the first numeral in a coordinate echo, not the actual answer at the end of the prose), and qualitative questions never had a machine verdict to begin with. The user needed to review the corpus by hand: read the question, read the answer, decide whether the system got it right, why or why not, and persist that judgment alongside the eval data so it can be re-read months later.

Before v6.9 the only way to do this was open the JSON files in an editor and reason from raw text. v6.9 turns it into a click-through workflow.

## What Shipped

**A fourth dashboard tab — "🔍 Manual Review."** Single new module `ui/review_view.py` exposing `render_review_tab(nodes_data)`. Sidebar with progress meter (`N / 82`), filters (reviewed/pending, folder, numeric/qualitative, **auto-result PASS/FAIL**), and a clickable question list with verdict icons. Detail panel with question text, expected vs. extracted (numeric only), answer, collapsed trace details, "Show entry nodes in graph" button, and a "Your review" form: 4 verdict buttons (Correct / Partial / Wrong / Skip), 0–5 score slider, predefined-tag multiselect plus free-text custom tag, notes textarea, and Save & Next / Next / Clear actions.

**Persistence: atomic JSON writes** to `logs/v7.7_baseline/manual_reviews.json`. The map is keyed by composite `<file_stem>::<question_id>` because question IDs are not globally unique — `Q9` appears in both `complex_analysis.json` and `linear_algebra.json` and would have silently overwritten each other with a bare-id key. Each review record stores its bare `question_id` for traceability. Atomic writes (`.tmp` + `replace`) protect against mid-write corruption.

**Adaptive layout.** When the chat is hidden the detail panel splits internally `[3, 2]` so the question and the form sit side-by-side; when visible they stack. Verdict buttons render as a 2×2 grid in the form column to keep labels readable in the narrower 40% slot. The existing `Fullscreen Graph` sidebar toggle is renamed to `Hide Chat Panel` (key=`hide_chat`) — same behaviour, accurate label, now usable from any tab. A matching in-tab `◀ Hide chat / ▶ Show chat` button uses an `on_click` callback to flip the same flag (callbacks fire before widgets re-instantiate, the only legal way to mutate a widget-bound key in Streamlit).

**Outcome filter.** Numeric questions fail-rate is 21/32 in the v7.7 baseline; the new `Auto-result: All / PASS / FAIL` radio in the question list narrows the corpus to exactly those, so the user can triage extraction artifacts in one pass.

**Operational fix: `.streamlit/config.toml`** with `fileWatcherType = "poll"`. The host machine's `fs.inotify.max_user_watches` is 65536 and saturated by other watchers (IDE indexers, etc.), causing `OSError: [Errno 28] inotify watch limit reached` on Streamlit boot. Polling adds modest CPU overhead but avoids the failure without sudo. Permanent system-side alternative documented inline.

**`.gitignore`** ignores `manual_reviews.json` and its `.tmp` companion — review data is user-generated and committed deliberately when the user is ready.

## What Didn't Need To Land

**No engine, traversal, or reasoner changes.** This sprint reads existing eval data and writes review JSON. The runtime is untouched.

**No LLM-as-judge or pre-populated verdicts.** Pre-loading machine judgments biases human review; the form starts empty per question.

**No corpus modification.** Tags and notes are reviewer commentary; rerunning queries, editing atomic files, or adding new questions are separate actions outside this tool.

**No multi-reviewer model.** A single `reviewer` field is enough for one user; future multi-reviewer scenarios can fork into separate JSON files rather than building permissions.

**No bulk actions yet.** A "skip all extraction artifacts" one-click action was prototyped on paper and deferred to v6.10 — the v7.7 data shows 21/32 numeric FAILs are this exact pattern, so the action would be high-value, but it adds scope to a sprint that already shipped its core feature.

## What's Next

**Web UI v6.10.** The bulk extraction-artifact action above. Trivial to implement on top of v6.9's persistence — match `expected_value` against `answer_text`, write `Correct` + tag `extraction artifact` for matches, write nothing for misses (still requires manual review).

**Engine-side, the actual v7.7 sprint** continues independently — bridge-aware traversal — and consumes the manual-review data only as a quality signal, not as a hard input.

---

# v7.7 Baseline Evaluation — Pipelined Per-Folder Measurement

**Release Date:** May 2026
**Theme:** Establish a complete pre-v7.7 measurement baseline against the linter-clean v7.6.6 corpus. Not a tagged release — pure evaluation tooling and a captured measurement. v7.7's bridge-aware traversal will be measured against this baseline.

## Why This Release

v7.6.5 / v7.6.6 closed the corpus-cleanup chapter, but the last full benchmark run was the v7.6.5 verification (FPGA 19/19, mechanics 5/5, BRG-Q1 49 N) — three questions, manually eyeballed for relevance. Before v7.7 commits to bridge-aware traversal changes, we need a real measurement across all 82 corpus questions, structured so each question's intent, entry nodes, traversed edges (with bridge_tier), citations, and answer are all captured and re-analysable post-hoc.

## What Shipped

**`--report-json` + structured batch runner.** `cli/query_runner.py` got a new `parse_questions_md()` that handles the two header conventions in the corpus (`# --- ID: Topic ---` and `# --- Topic N: Title ---`), joins multi-line questions, and attaches `>`-prefixed annotation lines as metadata. `main.py --report-json <path>` plumbs through to a structured per-question JSON document.

**Pipelined per-folder evaluation.** Six folders evaluated one at a time in order (mechanics → analytic_geometry → geometry_and_topology → complex_analysis → fpga → linear_algebra). Between each folder a 2–3 sentence checkpoint surfaces headline numbers and at most one flagged surprise; the user reviews while the next folder runs. Total wall-clock ~62 minutes; perceived productivity much higher because reading happens in parallel with compute.

**3-path rescore.** The first-pass auto-scorer flagged 8 numeric passes — a misleading number. `tools/rescore_evaluation.py` reads every JSON post-hoc and rescores: `expected_value` None → no scoring; number → try `**Answer:**`/`**Result:**` marker first, fall back to regex; string → case-insensitive substring match. New count: 15 passes across 32 genuine numeric questions plus 6 keyword questions correctly reclassified out of the numeric bucket.

**Cross-folder aggregates.** `tools/finalize_evaluation.py` produces graph coverage gaps (78 of 314 nodes never reached, 10 of 455 edges never fired) and bridge-tier usage tables (corpus vs evaluation). The aggregate section is appended to `EVALUATION.md` once all six folders are done.

## Headline Numbers

- 82 questions, 6 folders, 8 commits (one per folder + rescore + finalize)
- **Numeric pass rate: 11/32 (34%)** after rescore (was 8/38 on first pass — the loose `(\d+(?:\.\d+)?)` regex was grabbing input values, not answers)
- **Keyword pass rate: 4/6**
- **BRG-Q1 passed** (49 N) and its trace touched the entire 28-edge bridge inventory — every cross-pillar and cross-subdomain edge fired
- Bridge tier usage 91.4% / 5.7% / 2.9% vs corpus 93.2% / 4.2% / 2.6% — bridges roughly proportional

## Issues Surfaced

Three real defects, all out of scope but worth queuing for v7.7:

1. **Reasoner intent is a 4-key dict, not a string.** [reasoner.py:110](reasoner.py#L110) compares `intent == "root_cause"`, which is always False → the root-cause backward-BFS optimisation has never fired.
2. **Graph drift** since v7.6.6: SQLite is now 314/457 vs the v7.6.6 BASELINE 266/436, despite every batch run using `--keep-graph`. Likely entry-resolution side-effects in `reasoner.ask()`.
3. **Hard cap of 10 entry nodes** on every query produces a flat 70%-of-graph fan-out for math queries (vs 20–85% for FPGA topic-anchored queries) — exactly what bridge-aware traversal should fix.

## What's Next

v7.7 itself — bridge-aware traversal — measured against this baseline. The Web UI v6.9 Manual Review tab is the qualitative companion: the user clicks through each of the 82 questions and records verdict/score/tags/notes, persisting to `logs/v7.7_baseline/manual_reviews.json` for v7.7 to consume as a quality signal.

---

# v7.6.6 — Context Scope Cleanup Sweep

**Release Date:** May 2026
**Theme:** Mechanically clean the 24 residual `context_scope: Mathematics` warnings the v7.6.5 baseline reported. Land v7.7 against a provably linter-clean corpus.

## Why This Release

v7.6.5 shipped at 0 linter errors, 24 warnings — all cross-subdomain / cross-pillar bridges using the pillar-level name `Mathematics` where the linter expects the target's specific subdomain name (`Linear Algebra`, `Geometry And Topology`, `Analytic Geometry`). It was logged as a v7.7 follow-up; v7.6.6 collapses it into a 30-minute mechanical sweep instead, so v7.7's bridge-aware traversal lands on top of a fully clean baseline.

## What Shipped

**`tools/sweep_context_scope.py`** — a disposable script that walks the corpus, computes each node's canonical context from its directory location, finds relations whose stored `context_scope` disagrees, and patches the offending YAML field via a tightly-anchored regex. The script defaults to only touching values currently equal to `"Mathematics"`; an `--allow-any` flag lifts that guard for known follow-up cases.

**24 + 13 mechanical patches.** First pass: 24 `Mathematics` → canonical replacements across 14 atomic files. Second pass: 13 `Geometry and Topology` → `Geometry And Topology` casing fixes (the script's first canonicalisation kept "and" lowercase but the linter capitalises every word — the linter source is canonical). Total 37 surgical YAML field edits.

**Relink, no rebuild.** The change is metadata-only. Wiped runtime indexes (`knowledge_compiler.db`, `qdrant_data`) and non-glossary atomic artifacts; the 8 glossary `.kir.json` files survived intact. `main.py --densify` rebuilt the graph in 218 seconds. No LLM cost.

**Verification.** Linter: 0 errors, 0 warnings, 135/135 files passing ✓. Bridge tier 408/19/9 unchanged ✓. DB cross-subdomain context_scope values: `Geometry And Topology` (13), `Analytic Geometry` (4), `Linear Algebra` (2). DB cross-pillar values: `Linear Algebra` (5), `Classical Mechanics` (4). Zero `Mathematics` on any bridge edge ✓.

**`logs/v7.6.5/BASELINE.md`** updated with a v7.6.6 section documenting the new clean state. v7.7 will measure against this.

## What Didn't Need To Land

Benchmarks were not re-run. The change is metadata-only and the runtime doesn't consume `context_scope` at traversal time yet — that's exactly what v7.7's bridge-aware traversal will do. v7.7's first action will reconfirm benchmarks against this baseline.

## What's Next

v7.7 ships against a corpus that lints completely clean. Bridge-aware traversal can consume the now-correct context_scope field with confidence; the deterministic glossary loader bundled in v7.7 brings the cold-rebuild floor down from 58 min to ~30 min as originally targeted.

---

# v7.6.5 — Corpus Integrity Finalization + Clean v7.7 Baseline

**Release Date:** May 2026
**Theme:** Close the dataset cleanup chapter that's been running in parallel with v7.6.x engineering. Fix the few remaining residual issues, run a full cold rebuild against the cleaned corpus, capture baseline benchmark numbers, and tag the state. v7.7 then ships against a known-clean measurement foundation.

## Why This Release

The parallel cleanup pass was a long thread. It started with the v7.6.4 audit finding — the `causality_type: soft` migration cleared the data-correctness issues the linter had been masking. From there the user's manual review batches knocked the corpus down to 0 dangling references and 0 invalid causality types over several weeks. Two cog_psych files (04.01.0201, 04.01.0202) were the last residuals: free-text context_scope values that should have been canonical, a confidence at 0.68, and a spurious `causality_type` on a `similar_to` relation. v7.6.5 fixes all three, runs a fresh cold rebuild, and writes baseline numbers for the next phase to measure against.

## What Shipped

**Audit script (`tools/corpus_audit.py`).** Reports cross-corpus health (dangling targets, body-length distribution, threshold breaches, spurious causality on similarity). Returns non-zero exit code on blockers so it can gate sprint-start work. Complements `yaml_linter.py` — the linter validates per-file, the audit reports overall corpus state.

**Cog_psych residual fixes.** 04.01.0202 (`Estimation Bias in Verification`): removed `causality_type: correlative` from the `similar_to` relation (per `dataset.md`, similarity relations omit causality), bumped confidence 0.68 → 0.70 (the reasoning supports it), replaced free-text `context_scope` with canonical `Digital Logic` and `Cognitive Psychology`. 04.01.0201 (`Conway Law Team Fragmentation`): replaced `ASIC Design Teams with Multiple Clock Domains` and `Multi-Team ASIC Design` with canonical `Digital Logic` on both cross-pillar bridges.

**Body-length spec update (Option B).** The corpus has 17 atomic files in the 344–365 word range, plus another 19 between 251–343. The original 250-word target was conservative against a misread of the embedding model's actual 512-token capacity. v7.6.5 updates `dataset.md` to `180–300 words (hard ceiling 380)`. No content changes; the spec now matches the actual mxbai-embed-large headroom. The audit's `body_too_long` threshold tracks the new ceiling.

**Cold rebuild + benchmarks.** Wiped graph + vector store + compiled artifacts (LLM cache preserved); ran `cache_admin --recompile dataset_v7` then `main.py --densify`. 58 minutes total. Linter: 0 errors, 24 warnings, 135/135 files passing. Bridge tier: 408 / 19 / 9. si_unit: 13 nodes. Graph: 266 nodes, 436 edges. Benchmarks: FPGA 19/19, Mechanics 5/5, BRG-Q1 49 N ✓.

**`logs/v7.6.5/BASELINE.md`.** Frozen reference for v7.7. Records corpus state, graph totals, bridge tier distribution, benchmark answers, build timing — everything v7.7's bridge-aware traversal and deterministic glossary loader will be measured against.

## What Didn't Quite Land

- **Acceptance #8 ("<10 linter warnings") not met.** 24 remain. They are uniform — cross-pillar / cross-subdomain bridges using `context_scope: Mathematics` where the target subdomain is `Linear Algebra` or `Geometry And Topology`. No data-correctness implications. v7.7 or a small follow-up sweep can clear them mechanically.
- **58-min rebuild vs ~30-min target.** The 12 newly-authored atomic files between v7.6.4 and v7.6.5 invalidated their artifacts; the multi-glossary LLM extraction also runs even with cache hits. The deterministic glossary loader (already queued for v7.7) is the targeted fix and should bring the floor back to ~30 min.

## What's Next

v7.7 picks up bridge-aware traversal (consuming the now-stable `bridge_tier` distribution) bundled with the deterministic glossary loader (eliminates the multi-minute LLM glossary cost). Both feed off the v7.6.5 baseline numbers.

---

# Web UI v6.8 — Dataset Cleanup Tab + v7.6.x Field Surfacing

**Release Date:** May 2026
**Theme:** Make the existing Streamlit dashboard genuinely useful for the active dataset cleanup work. The FPGA-only-era domain filter is gone; the v7.6.x metadata fields are visible; and there's a third tab dedicated to the linter output.

## Why This Release

v7.6.4 surfaced 28 linter warnings the user is now actively cleaning. Reading them as raw stdout is friction the dashboard should remove. v6.8 brings the linter into the UI, and while it's open it also fixes a few stale pieces that the polymath corpus expansion exposed.

The relation between v7.6.x and v6.8 is symbiotic: v7.6.x added the schema fields (`bridge_tier`, `causality_type`, `si_unit`) and tightened the lint-time checks, and v6.8 makes that work *visible* — fields appear in tooltips, the bridge-tier toggle reveals the corpus's cross-pillar topology at a glance, and the Cleanup tab turns the linter output into actionable rows.

## What's New

### 1. Dataset Cleanup tab

Third tab alongside Graph + Statistics. Runs `python tools/yaml_linter.py --dataset dataset_v7 --json` on first render, caches results, and displays findings as a filterable list. Filters compose: severity (error / warning), file substring, message substring. Each row shows a severity icon, the last 3 path segments, and the message; a Focus button (when the file resolves to a graph node) centers the graph view on that node, and a Show path button reveals the full path for manual copy.

Re-run linter button clears the cache and re-runs the subprocess — useful after fixing a finding externally and wanting to see it disappear.

### 2. v7.6.x fields in tooltips

- **Edge tooltip** now shows `bridge_tier` (with underscore-stripped label) and `causality_type` (when present) alongside the existing relation/weight/citations/scope/reasoning fields.
- **Node tooltip** shows `si_unit` (code-formatted, e.g. `kg·m/s`) when the field is populated. Non-quantity nodes are unchanged.

### 3. Color edges by bridge tier (toggle)

New sidebar toggle. When active, edges color via a tier-aware palette: neutral grey for same-subdomain, cyan for cross-subdomain, rose for cross-pillar. The legend swaps to match. With v7.6.3's bridge_tier fix in place (363/19/9 distribution) the toggle gives an at-a-glance view of where the cross-pillar topology lives — most of the graph fades into background grey, the few bridges into mathematics or mechanics pop.

### 4. Dynamic domain filter

The sidebar's domain multiselect is now populated from the loaded graph rather than a hardcoded list. Loading the dashboard on `dataset_v7` shows linear_algebra, geometry_and_topology, complex_analysis, classical_mechanics, digital_logic, cognitive_psychology, analytic_geometry — actual corpus content, not stale FPGA-era values.

### 5. Linter `--json` flag

`python tools/yaml_linter.py --dataset dataset_v7 --json` emits a structured JSON document on stdout. Existing CLI behaviour is preserved when `--json` is omitted; both modes share the same finding logic so they can't drift.

## Verification

- Streamlit boots cleanly (`/` HTTP 200, `/_stcore/health` `ok`).
- All UI modules import cleanly; `web_ui.py` parses; `legend_html`, `get_distinct_domains`, `_try_resolve_node` smoke-tested with stand-in data.
- `--json` output: 28 warnings, summary `135/0/135` (matches the human-readable `--dataset` invocation).

## What's Next

v6.9 or v7.7 candidate features deferred from v6.8: Bridge Health summary card in the Stats tab, confidence-threshold slider, linter→fix buttons. The full 4-panel editor (Wikipedia + AI + text + graph) is a separate sprint and a separate conversation.

---

# v7.6.4 — Validation Tightening

**Release Date:** May 2026
**Theme:** Make corpus-quality bugs catchable at lint time. The user was finding mechanical bugs by careful manual review that the tooling should have caught — `causality_type: soft` (invalid per `dataset.md` but historically advised by the linter), wrong `context_scope` on cross-pillar bridges, below-threshold `confidence`. v7.6.4 closes those gaps in one coordinated pass.

## Why This Release

Three things had drifted out of agreement:

- **`dataset.md`** said: `causality_type` allowed values are `hard` or `correlative`. The field is optional (omitted for `similar_to`, `trades_off`).
- **The linter** advised behavioral nodes to use `soft` or `correlative`, contradicting `dataset.md`.
- **The JSON schema** required `causality_type` on every relation and accepted `hard | soft | correlative`.
- **The Pydantic `RelationEdge`** had no `causality_type` field at all — accepted any string from YAML, never validated.

The corpus accumulated 24 instances of `causality_type: soft` (across 19 files) by following the linter rather than `dataset.md`. The Pydantic gap meant nothing flagged the inconsistency at runtime. The JSON schema's "required" stance produced 4 false-positive linter failures on files using `similar_to` (which legitimately omits the field).

The decision was the obvious one: `dataset.md` is canonical. v7.6.4 brings the linter, JSON schema, and Pydantic into agreement, migrates the corpus, and adds two new style checks that should also be at lint time.

## Major Changes

### 1. Pydantic enforces `causality_type`

`RelationEdge.causality_type: Optional[Literal["hard", "correlative"]] = None`. Field is optional and validates strictly. The atomic loader plumbs the value through (previously silently dropped at the loader layer). Authoring `causality_type: soft` raises `ValidationError` at load time. The bug becomes uncatchable beyond authoring time.

### 2. JSON schema corrected

Removed `causality_type` from the relation `required` list (it's optional per `dataset.md`). Narrowed the enum from `[hard, soft, correlative]` to `[hard, correlative]`. The four pre-existing "missing causality_type" failures on files using `similar_to` (`vector_3d`, `sine_function`, `law_of_cosines`, `determinant_2x2`) are resolved structurally — the data was correct; the schema was wrong.

### 3. Linter `VALID_CAUSALITY_TYPES` + corrected behavioral warning

`tools/yaml_linter.py` now has a `VALID_CAUSALITY_TYPES = {"hard", "correlative"}` constant and validates every relation's `causality_type` against it. The behavioral warning text was updated from `"expected soft or correlative"` to `"expected 'correlative' or absent"`, aligning with `dataset.md`.

### 4. Cross-pillar / cross-subdomain bridge consistency

New linter warning: when a bridge edge's `context_scope` doesn't match the target's canonical subdomain context, fire a warning. The canonical context map is **derived from the directory structure** at lint time, not hardcoded — `01_classical_mechanics` → "Classical Mechanics", `01_digital_logic` → "Digital Logic". As the corpus grows new subdomains, the linter discovers their canonical names automatically.

### 5. Low-confidence warning with `_unverified` exemption

Relations with `confidence < 0.70` warn at lint time. The legitimate exception is files whose slug ends with `_unverified` (`03.01.01.0142_four_ff_synchronizer_unverified.md` is the established model). Speculative content stays speculative; everything else gets pushed toward proper sourcing.

### 6. Corpus migration: 19 files, 24 instances

`causality_type: soft` → `causality_type: correlative` corpus-wide. Mechanical rewrite; no body-text or other field changes. Coordinated with the user's parallel manual cleanup batches so no double-edits occurred. After migration: `grep -rl 'causality_type: soft' dataset_v7/` returns nothing.

### 7. Synthetic acceptance tests

Three throwaway test fixtures (in `/tmp/v7.6.4_synthetic/`) verify the new checks:
- Dangling target → `[FAIL] unknown target_node_id` ✓
- `causality_type: soft` → `[FAIL]` from both JSON schema and the new VALID_CAUSALITY_TYPES check ✓
- Cross-pillar bridge with wrong `context_scope` → `[WARN]` naming the target's canonical context ✓

## Rebuild Cost

`ir/schema.py` change bumps `compilation_version`. The change is backwards-compatible (optional field, default `None`); used the v7.6.3 manifest restamp trick to preserve cached glossary artifacts. Net rebuild cost: relink only, ~30-60 seconds. No LLM re-extraction.

## What's Next

v7.7 picks up bridge-aware traversal (consuming the now-correct `bridge_tier` values) plus the deterministic glossary loader from the v7.6.2 backlog. The user's parallel cleanup of the 28 newly-flagged warnings (mostly cross-pillar `context_scope` mismatches the linter now catches) is independent of v7.7's code work and can land alongside it.

---

# v7.6.3 — Post-Rebuild Bug Fixes

**Release Date:** May 2026
**Theme:** Two small, surgical bug fixes surfaced by the v7.6.2 cold-rebuild verification. Both were caught by acceptance criteria the rebuild prompt mandated; the patching policy ("don't patch the link phase autonomously") correctly held the autonomous agent back, and the user merged the diagnosis into a targeted v7.6.3 release.

## Why This Release

v7.6.2 shipped clean — 30-min cold rebuild, all 8 glossaries materialised, 12 backfilled `si_unit` values authored, 360 edges with `bridge_tier` populated. Then verification ran. Two failures.

**`bridge_tier` was wrong on every edge.** All 360 edges showed up as `cross_pillar`. The diagnosis was clean: `_compute_bridge_tier` was called from the link phase with slug IDs (`concept_betti_number`) rather than hierarchical IDs (`01.01.01.0301`). Splitting a slug on `.` yields a one-element list; two slugs always differ on their first element; result is always `cross_pillar`. The fix is to compute the tier at relation-construction time inside the atomic loader, where both endpoints' hierarchical IDs are still in scope, then delete the wrong link-phase call. ~5 lines added, 1 line removed, but it touches the link phase — which is exactly what the rebuild prompt's patching policy listed as "stop and report."

**`si_unit` was missing on `negative_slack`.** 11 of 12 backfilled rows present; the 12th was a `FailureNode` and v7.6.2 had only added the field to `ConceptNode`. Two reasonable resolutions: re-author the file as `concept`, or move the field to `BaseNode`. v7.6.3 picked the second because the failure classification drives genuine arbitration laws (no-phoenix law, etc.) — losing it for the sake of a unit string is the wrong tradeoff. `si_unit` describes a property of the *quantity* a node represents, not its *taxonomic role*. The fix generalises cleanly: every node type can now carry a unit when it represents a measurable quantity. Future-proof for failure modes with severity (`negative_slack` in seconds), patterns with throughput (a sampling pattern in Hz), etc.

The relink path is deterministic — no LLM cost. Wipe SQLite + Qdrant, delete only non-glossary artifacts (preserve the expensive cached glossary IRBatches), restamp the manifest's `compilation_version` so the backwards-compatible schema bump doesn't trigger a re-extraction, then `python main.py --path ./dataset_v7 --densify`. ~1-2 minutes total. The user got back to a verified-correct state without paying the 25-min glossary cost again.

## Major Changes

### 1. `bridge_tier` computed at relation construction

`ingestion/atomic_md_loader.py` now computes `bridge_tier` while building `RelationEdge` objects, using the YAML frontmatter's hierarchical `node_id` as the source and the `relations[].target_node_id` as the target. Both are dotted strings like `01.01.02.0413`, which is exactly what `_compute_bridge_tier` was designed to consume. The buggy link-phase call in `_process_and_commit_batch` is gone; the matching one in `resolve_vector_synonyms` is gone too (vector-synonym `similar_to` edges now use the SQL `same_subdomain` default — by definition synonyms are usually within-subdomain, and rebuilding hier-ID lookup logic just for those edges is overkill).

Post-relink distribution: 363 `same_subdomain` (92.8%), 19 `cross_subdomain` (4.9%), 9 `cross_pillar` (2.3%). Sample: `concept_betti_number → concept_euler_characteristic = same_subdomain` ✓; `concept_roots_of_unity → concept_unit_circle = cross_subdomain` ✓; `concept_sine_function → pattern_inclined_plane_analysis = cross_pillar` ✓.

### 2. `si_unit` lives on `BaseNode`

Moved from `ConceptNode` to `BaseNode` in `ir/schema.py`. The field is optional (`Optional[str] = None`), so existing artifacts without it deserialize fine — the schema change is backwards-compatible despite bumping `compilation_version`. The atomic loader now populates `base_fields["si_unit"]` once and passes it through to whichever node-type constructor runs (concept / pattern / failure).

Post-relink: 13 `si_unit` rows in SQLite. The 12 backfilled nodes from v7.6.2 plus `concept_linear_momentum: kg*m/s` (the file was authored with `si_unit` between sessions; surfaced naturally now that all node types accept it).

### 3. Verification

- Mechanics 5/5 PASS, including MECH-Q5's unit-conversion catch (the LLM correctly identifies the kg × ft/s² inconsistency and produces 15.24 N).
- FPGA 19/19 PASS (run after the relink; see `logs/v7.6.3/bench_fpga.log`).
- Linter: 125/10/135. The 10 failures are dangling `target_node_id` references in 12 atomic files added between sessions; pre-existing, not v7.6.3-induced. Sprint scope explicitly excludes fixing pre-existing data; the user can address those in their next authoring pass.

## What's Next

v7.7 picks up bridge-aware traversal (consuming the now-correct `bridge_tier` values), the deterministic glossary loader from the v7.6.2 backlog (eliminates the 25-min LLM glossary cost on cold rebuilds), and the `prune_orphaned_nodes` follow-up for `--keep-graph`.

---

# v7.6.2 — Cache Hardening, Bridge Tier Tagging, Multi-Glossary Loader, `si_unit` Metadata

**Release Date:** May 2026
**Theme:** Plumbing release. Seven interlocking changes that all share a single cold rebuild — bundled into one sprint to amortise the rebuild cost. Originally scheduled as v7.6.1 (cache + bridge_tier + glossaries) plus v7.6.2 (`si_unit`); merged into one release after both turned out to require the same `compilation_version` bump.

## Why This Release

Three cracks were widening at the foundation. None were user-visible bugs yet; all would have become silent corruption risks as the corpus grew.

**The `_kir_stem` cache-key bug.** Listing `data/compiled/dataset_v7/` showed flat basenames (`01.01.02.0405_dot_product.md.kir.json`) instead of the intended path-encoded form (`01_formal_sciences__01_mathematics__02_linear_algebra__01.01.02.0405_dot_product.md.kir.json`). The intent was to make path encoding uniqueify same-basename files across directories. The implementation had a `Path.relative_to` call that raised `ValueError` because one path was absolute and one was relative; the fallback returned the bare basename. Two `glossary.md` files in different directories would have silently overwritten each other's artifacts. Fixed by resolving both paths before `relative_to`. Already deployed in code; this release ensures the rebuild produces the path-encoded names on disk.

**Manifest portability.** Manifest dict keys were `str(source_path)`, which meant absolute-vs-relative `--path` invocations or different cwds invalidated every entry. Run from `~/projects` and the cache hit rate is fine; run from `/tmp` and every file looks new. v7.6.1 routes every key through a `_manifest_key` helper that returns a stable resolved-relative form, with a one-shot legacy fallback that rewrites old keys on next save.

**The `--rebuild` inversion.** The modern compilation cache was gated behind a flag named `--rebuild` — destructive-sounding, opt-in. Without it, a legacy SQLite-hash-skip path ran instead. v7.6.1 inverts this: the cache is always active, and the SQLite/Qdrant wipe (the actually-destructive part) is the default, gated by `--keep-graph` if you want incremental linking. The legacy hash-skip path is deleted entirely. `--rebuild` becomes a deprecated alias that prints a stderr notice and proceeds. Removed in v7.8.0.

**The multi-glossary gap.** The pre-sprint authored eight glossaries — one root and seven subdomain — but the loader still picked the first one `os.walk` returned and dropped the rest. v7.6.1 walks every `glossary.md`, computes a directory-derived dotted scope prefix, and ingests each as its own `.kir.json` artifact. The path-encoding fix is what makes this safe: eight distinct glossary artifacts in `data/compiled/dataset_v7/`, no collisions.

## Major Changes

### 1. Path-encoded artifact filenames

`data/compiled/dataset_v7/` now contains entries like `01_formal_sciences__01_mathematics__02_linear_algebra__01.01.02.0405_dot_product.md.kir.json`. The `__` separator encodes the directory hierarchy; same-basename collisions are structurally impossible.

### 2. Portable manifest keys

Manifests survive cwd changes, `--path` style changes (relative vs absolute), and project relocations. Legacy keys are migrated lazily on next save, with a one-line `INFO` log on first conversion so you can confirm the migration ran.

### 3. `--rebuild` is now the default; `--keep-graph` is the opt-out

`python main.py --path ./dataset_v7 --densify` is the canonical first-build invocation. `--keep-graph` skips the SQLite/Qdrant wipe for fast iteration. `--rebuild` still works but prints a deprecation notice.

### 4. `bridge_tier` on every edge

Every `RelationEdge` now carries `bridge_tier ∈ {same_subdomain, cross_subdomain, cross_pillar}`. Computed at link time from the dotted node_id prefixes; populated in SQLite via an idempotent `ALTER TABLE`. The v7.7 traversal layer will consume this for tiered decay penalties — this release is the data-side preparation.

### 5. Multi-glossary loader

`main.py` walks every `glossary.md`, derives a scope prefix from the directory's leading `NN_` digits, and ingests each as a separate artifact. The scope prefix is now plumbed through `process_ingestion_queue` for the v7.7 scoped-protection enforcement.

### 6. Root glossary as cross-cutting only

`dataset_v7/glossary.md` shrinks from 53 entries to 3 (`Dimensional Analysis`, `Newton (N)`, `SI Units`). Subdomain glossaries own the rest. The "most-specific glossary wins" rule means an expert curating one subdomain glossary cannot silently conflict with another. Demoted acronyms — `(F)`, `(m)`, `(a)`, `(FBD)`, `(BRAM)`, `(CDC)`, `(CE)`, `(LUTRAM)`, `(FSM)`, `(PLL)`, `(SEU)`, `(STA)`, `(TMR)`, `(N)` — are preserved as parenthesised glossary entry titles plus atomic-file alias frontmatter.

### 7. `si_unit` metadata on concept nodes

`ConceptNode` gains an optional `si_unit: Optional[str] = None` field, persisted as a `nodes.si_unit` column in SQLite. Twelve atomic files are backfilled — six mechanics quantities (force, mass, acceleration, kinetic/static friction, normal force) and six digital-logic timing intervals (setup time, hold time, clock skew, negative slack, recovery time, removal time). Format is SymPy-parseable: `"N"`, `"kg"`, `"m/s**2"`, `"s"`.

The framing matters: Gemini surfaced the broader "physics compiler with dimensional traversal" idea, which is correctly v9.0+ R&D track territory and depends on the flattened-AST representation we explicitly deferred. The cheap subset — `si_unit` as plain metadata that travels with the concept — lands now and earns its keep when v7.10 (numeric guardrails) and v7.11 (equation nodes) consume it. v7.6.2 itself does no validation; it just stores the field.

## Migration

One cold rebuild after upgrade:
```
python tools/cache_admin.py --recompile dataset_v7
python main.py --path ./dataset_v7 --densify
```

The first command deletes existing `.kir.json` artifacts; the second compiles fresh ones with path-encoded names and `bridge_tier` populated.

## What's Next

v7.7 picks up the traversal-side work that consumes `bridge_tier`: tiered BFS decay, cross-pillar promotion gating, the `🌉 BRIDGE EVIDENCE` section in the Evidence Matrix, and the `prune_orphaned_nodes` follow-up for `--keep-graph`. v7.10 introduces format normalisation and unit-mismatch detection over `si_unit`; v7.11 adds equation nodes that use `si_unit` for dimensional bookkeeping.

---

# v7.6.0 — Mathematics Corpus & Cross-Pillar Bridges

**Release Date:** May 2026
**Theme:** First polymath corpus — geometry, linear algebra, and analytic geometry land alongside the existing FPGA and mechanics nodes, with cross-pillar bridge edges that let the reasoner compose a theorem with a physical law in one traversal.

## Why This Release

v7.5 restructured the dataset into a deep pillar/subdomain/specialty hierarchy with seven scientific layers. v7.6 fills the formal-sciences pillar for the first time and validates the cross-pillar bridge architecture end-to-end against a numeric benchmark.

## Major Features

### 1. 43 New Mathematics Nodes

Three subdomains of `01_formal_sciences/01_mathematics/`:
- **`01_geometry_and_topology/`** (14 nodes): right triangle, Pythagorean theorem (+ application), hypotenuse, sine/cosine/tangent functions, angle/radians, unit circle, law of sines/cosines, triangle angle sum, Euclidean and non-Euclidean geometry.
- **`02_linear_algebra/`** (23 nodes): 2D/3D vectors, vector addition, scalar multiplication, dot product, cross product, magnitude, unit vector, projection, basis vectors, linear independence, 2×2 determinant, matrix definition/multiplication/inverse/transpose/identity/square, linear systems, Gaussian elimination, row echelon form, Cramer's rule, solution set.
- **`03_analytic_geometry/`** (6 nodes): Cartesian coordinate system, distance formula, midpoint formula, circle equation, triangle area, similar triangles.

All nodes are `axiomatic`-layer, declared via atomic Markdown with hierarchical `node_id` values matching their directory pillar prefix (`01.01.01.*`, `01.01.02.*`, `01.01.03.*`).

### 2. Cross-Pillar Bridge Edges

`concept_sine_function` and `concept_cosine_function` now bridge to `pattern_inclined_plane_analysis` (mechanics, `02_natural_sciences`). The BRG-Q1 benchmark exercises this end-to-end: "parallel gravity component on a 30° incline" → traverses sine identity → composes Newton's second law → returns 49.0 N within tolerance.

### 3. Cross-Pillar Contradiction Pairs

Two new `contradicts` edges encode genuine paradigm splits:
- Euclidean Geometry ↔ Non-Euclidean Geometry
- Non-Euclidean Geometry ↔ Triangle Angle Sum (the angle-sum-equals-180° theorem holds only in Euclidean frames)

These appear in the synthesis DOMAIN CONFLICTS section before causal evidence.

### 4. Subdomain Schemas

`_schema/domain_schema.json` files created for `01_mathematics/`, `01_geometry_and_topology/`, `02_linear_algebra/`, `03_analytic_geometry/`. Each declares `axiomatic`-layer enforcement and inherits global rules via `extends`.

### 5. Linter Fix

`atomic_node.schema.json` requires `context_scope` on every relation; v7.6 batch-added `context_scope: Mathematics` to all 43 new files. Additionally fixed: `01.01.02.0411_linear_independence` (`enables → used_in` for determinant) and `01.01.02.0412_determinant_2x2` (`similar_to` causality_type `hard → correlative`).

## Validation

| Benchmark | Result |
|---|---|
| `baseline_geometry_v7.md` | 37/37 succeeded — BRG-Q1 numeric: 49.0 N ✓ |
| `baseline_linear_algebra_v7.md` | 44/44 succeeded |
| `baseline_analytic_geometry_v7.md` | 18/18 succeeded |
| FPGA regression | 19/19 ✓ unchanged |
| Mechanics regression | 5/5 ✓ unchanged |

Final graph: 196 nodes, 273 edges, 8 contradicts edges, 36 isolated (pre-existing glossary tail).

---

# v7.5.0 — Pre-Geometry Corpus Restructuring (M.1–M.6)

**Release Date:** May 2026
**Theme:** Six interdependent migrations executed in one pass to make the corpus polymath-ready: deep pillar hierarchy, seven-layer scientific enum, hierarchical string node IDs, schema cascade, ingestion-skip rules, and linter overhaul.

## Why This Release

The v7.2 corpus was hardware-only with a four-value `physics/timing/architecture/rtl` layer enum and flat 4-digit integer node IDs. Adding mathematics, social science, and applied-engineering nodes to the same flat namespace would have collided. v7.5 is the structural foundation for the math corpus that ships in v7.6.

## Major Migrations

### M.1 — Directory Restructuring
`dataset_v7/` reorganized into pillar/subdomain/specialty paths matching OECD academic taxonomy:
- `02_natural_sciences/01_classical_mechanics/` (10 mechanics nodes)
- `03_applied_sciences/01_computer_engineering/01_digital_logic/` (41 FPGA nodes)
- `04_social_sciences/01_cognitive_psychology/` (2 social-science nodes)
- `_schema/` directories created at every level

### M.2 — Seven-Layer Scientific Hierarchy
Replaced the four-value hardware enum with seven values spanning all sciences:
`axiomatic`(0) → `empirical`(1) → `mechanistic`(2) → `computational`(3) → `systemic`(4) → `behavioral`(5) → `applied`(6).
All 52 atomic files migrated; legacy coercion fallback kept in `ir/schema.py` so existing serialized artifacts continue to load.

### M.3 — Hierarchical String Node IDs
Format: `{pillar:02d}[.{sub:02d}[.{specialty:02d}]].{seq:04d}` (e.g., `02.01.0001`, `03.01.01.0101`).
- `schemas/atomic_node.schema.json`: `node_id` and `target_node_id` changed to string with regex pattern.
- `schemas/id_registry.json`: canonical hierarchical ID → relative file path map (52 entries).
- `atomic_md_loader._get_node_id_map`: `Dict[int, str] → Dict[str, str]`.

### M.4 — Schema Cascade
Ten `_schema/domain_schema.json` files (global + per-pillar + per-subdomain) form an `extends` inheritance chain. Children override parents on conflict. Newton's second law mediator check updated to hierarchical IDs.

### M.5 — Ingestion Skip Rules
No code change required: existing `_is_meta_path()` already skips any `_`-prefixed directory, so `_schema/` joins `_meta/` automatically.

### M.6 — `tools/yaml_linter.py` Overhaul
- Validates hierarchical `node_id` format against `^\d{2}(\.\d{2}){0,2}\.\d{4}$`
- Validates `node_id` pillar prefix matches directory pillar number
- Validates `layer` against the seven-value enum
- Warns on `behavioral` layer with `causality_type: hard`
- Checks `_schema/` directories exist for every second-level subdirectory

## Migration Mechanics

All six tasks shipped in a single Python migration script (`/tmp/migrate_v75.py`). The 124-node, 170-edge graph reproduced exactly after migration. The migration is idempotent and reversible via git.

---

# v7.2.5 — Incremental Compilation

**Release Date:** May 2026
**Theme:** Compile once, link fast — `.kir.json` artifact cache eliminates redundant LLM extraction on unchanged files.

## Why This Release

Full rebuilds on a 10-file dataset took ~10 minutes because every file was re-sent to the LLM regardless of whether it had changed. Editing a single document meant waiting for the entire dataset to re-extract. v7.2.5 introduces a two-phase compile→link model that makes single-file changes near-instant.

## Major Features

### 1. Compile → Link Pipeline

Ingestion is now split into two phases:

- **Compile phase:** Each source file is compiled to a `.kir.json` artifact stored in `data/compiled/{dataset_name}/`. A `_manifest.json` tracks file hashes and compilation versions. Files are recompiled only when stale.
- **Link phase:** All artifacts are loaded and committed to SQLite + Qdrant from a cleared graph. The link phase is always reproducible — consensus weights and citation counts are never accumulated across separate link runs.

### 2. Staleness Detection

An artifact is considered stale when:
- The source file's MD5 hash has changed (content edit), OR
- The file is non-deterministic (prose/PDF/JSON) AND `compilation_version` changed.

`compilation_version = SHA-256(domain_prompts.json || ir/schema.py)`. Atomic `.md` files are immune to compilation version changes and recompile only on content edits.

### 3. New CLI Flags

| Flag | Effect |
|---|---|
| `--rebuild` | Clear graph, compile stale only, link all artifacts |
| `--rebuild --recompile` | Force recompile all files before linking |
| `--rebuild --clean` | Delete compiled artifacts, force full cold recompile |

### 4. `IRBatch` Serialization

Three new methods on `IRBatch` in `ir/schema.py`:
- `to_json()` — serialize to dict for artifact storage
- `from_json(data)` — deserialize from artifact
- `merge(batches)` — concatenate multiple chunk batches into one artifact (dedup happens at link time)

### 5. Cache Administration Tool

`tools/cache_admin.py` gains two new subcommands:
- `--compilation-stats` — artifact counts, sizes, stale counts per dataset
- `--recompile DATASET` — delete artifacts to force next rebuild to recompile

## Performance

| Scenario | Time |
|---|---|
| Cold rebuild (no artifacts) | ~10 min (unchanged) |
| Warm rebuild (all artifacts fresh) | < 30 s |
| Single-file change | ≈ LLM extraction time for that file only |

---

# v7.2.0 — Atomic Ingestion & Classical Mechanics Domain

**Release Date:** May 2026
**Theme:** Structured YAML-frontmatter `.md` files bypass the LLM entirely for deterministic, curated knowledge injection.

## Major Features

### 1. Atomic Markdown Loader

`ingestion/atomic_md_loader.py` — new `AtomicMarkdownLoader` implementing the `FileLoader` Protocol. YAML-frontmatter `.md` files with `id`, `name`, `node_type`, `layer`, `relations`, etc. are parsed directly into an `IRBatch` without any LLM call. Output is identical across every run for the same input.

### 2. FileLoader Protocol

`ingestion/loaders.py` defines a `FileLoader` Protocol with `can_handle(path)` and `load(path)` methods. Loaders are checked in priority order. `AtomicMarkdownLoader` is checked before `MarkdownLoader`, ensuring structured files are never sent to the LLM.

### 3. Source-Type Weighting

The consensus formula now incorporates source authority:

```
multiplier = {primary: 1.0, secondary: 0.85, tertiary: 0.70}[source_type]
weight = min(1.0, confidence * multiplier + 0.05 * (n_sources - 1))
```

Glossary nodes (primary) retain full confidence. Standard dataset files (secondary) are scaled to 0.85×. This prevents low-authority sources from elevating edges to the authority-language threshold (≥ 0.85).

### 4. Physical Law Mediator Check

`reasoning/law_enforcer.py` — post-traversal check that warns when a source→target direct edge exists but the required physical mediator node is absent from the retrieved subgraph. Prevents the synthesis LLM from reaching causal conclusions without the intermediate mechanism in evidence.

### 5. Alias Conflict Detection

`graph/canonicalizer.py` — detects when a new node's slug collides with an existing node. Same-pillar: deterministic merge. Cross-pillar: logged to `data/alias_conflicts.log`.

### 6. `pillar` Field

`BaseNode` gains an optional `pillar` field (e.g., `digital_logic`, `classical_mechanics`). Required for alias conflict classification. Propagated through atomic loaders and the KIR JSON payload.

### 7. Classical Mechanics Domain

New `classical_mechanics` domain value in `BaseNode` and `domain_schema.json`. Enables the mechanics dataset (`dataset_mechanics_mini/`) with 10 atomic files + glossary. Verified: 5/5 benchmark questions pass, 3/3 numeric assertions match.

---

# v7.1.5 — LLM & Embedding Cache

**Release Date:** April 2026
**Theme:** Eliminate redundant Ollama API calls with a persistent SQLite cache for both LLM responses and embedding vectors.

## Major Features

### 1. LLM Response Cache

`graph/llm_cache.py` — `LLMCache` caches prompt→response pairs keyed by SHA-256(model + call_type + prompt). Cache hits skip the Ollama API call entirely. Configurable per call type (`extraction`, `analysis`, `synthesis`).

### 2. Embedding Cache

Embedding vectors for node text are cached in the same SQLite DB. Qdrant batch upserts reuse cached vectors, eliminating GPU inference for nodes seen in prior runs.

### 3. Cache Administration

`tools/cache_admin.py` with subcommands: `--stats`, `--clear`, `--invalidate-model MODEL`, `--invalidate-older-than N`, `--inspect KEY`.

## Performance

Warm rebuild of 10-file dataset from 10 min → < 60 s (LLM + embedding cache hits cover all unchanged content).

---

# v6.7 — The "Grounded Authority" Update

**Release Date:** April 28, 2026
**Theme:** From consensus to *arbitration* — the engine now detects and resolves cross-domain conflicts rather than smoothing over them.

---

## Why This Release

v6.6 established the "Grounded Authority" foundation: physics-first layer hierarchy, intent-aware traversal, functional role filtering, and the Evidence Matrix. However, the system still could not detect that Clock Gating is correct ASIC practice and a dangerous FPGA anti-pattern at the same time. When fed both an ASIC manual and an FPGA manual, it would produce hedged, non-committal answers instead of authoritative domain arbitration.

v6.7 closes that gap.

---

## Major Features

### 1. Domain Conflict Detection — The `contradicts` Relation

Three new few-shot examples in `domain_prompts.json` explicitly teach the extraction model to identify cross-domain contradictions. When the LLM sees that Clock Gating is recommended in one domain but forbidden in another, it now emits a `contradicts` edge between the two concepts rather than silently picking one.

The `contradicts` relation is treated as inviolable — it is never pruned by ontology laws, always surfaces in the Evidence Matrix, and directly triggers authority-language synthesis.

### 2. Structured Law Enforcement

`domain_schema.json` now contains a `structured_laws` array — machine-readable objects that the `_enforce_ontology_laws` method evaluates programmatically. Three laws are active:

- **`ontology_law_no_phoenix`:** Failure nodes cannot fix things. Eliminates the class of hallucinations where a failure symptom is presented as a cure.
- **`functional_law_power_reset_isolation`:** Power-domain nodes cannot directly fix reset-domain failures. Prevents spurious cross-contamination between unrelated functional hierarchies.
- **`arbitration_law_fpga_supremacy`:** In FPGA-context queries, ASIC curative edges are suppressed when a `contradicts` edge exists for that node. FPGA Fabric knowledge overrides ASIC Design knowledge.

New laws can be added to `domain_schema.json` without any Python code changes.

### 3. Priority Evidence Matrix — Conflicts Before Causes

The Evidence Matrix injected into the synthesis prompt now has two sections. The `⚠️ DOMAIN CONFLICTS DETECTED` table appears *before* the causal evidence table. The synthesis LLM reads the conflict arbitration first, before processing supporting relationships, which forces it to resolve contradictions rather than ignore them.

### 4. Split LLM Architecture

`ReasoningEngine` now accepts a separate `analysis_llm_client` parameter. Intent classification and entity extraction use `phi4:14b` (fast, no chain-of-thought). Final synthesis is reserved for `deepseek-r1:14b`. This eliminates 15–25 seconds of `<think>` token overhead per query on the analysis step — saving approximately 4 minutes per 13-question batch.

### 5. Bounded Bayesian Consensus

Replaced the unbounded log-multiplicative accumulation formula with:

```
weight = min(1.0, 1 - (1 - confidence)^n_sources)
```

Consensus weights are now guaranteed to stay in `[0, 1]`. The old formula produced values like `1.61`, which made weight comparisons meaningless and caused false "low confidence" filtering on well-supported edges.

---

## Bug Fixes

**Edge deduplication during BFS traversal**
The old `get_decayed_subgraph` deduplication compared full edge dicts, which included the `decayed_weight` field that changed at each traversal depth. The same edge could appear multiple times in the subgraph. Fixed by deduplicating on `edge["id"]`.

**Incorrect decay compounding**
Queue entries were using `edge["decayed_weight"] * decay_factor` instead of `edge["weight"] * current_weight * decay_factor`, squaring the decay on re-visited paths. Fixed.

**`_node_type` not available in law enforcement**
Structured laws evaluate `src.get("_node_type")` but this field was never populated in the node dict returned from `get_decayed_subgraph` — it lived only in the SQLite `type` column. Fixed by injecting `node_data["_node_type"] = n_row["type"]` during graph traversal.

**Entry nodes silently pruned**
When all edges from a query entry node were pruned by ontology laws, the entry node itself disappeared from the final node list, producing false "topic not in graph" responses. Fixed by always preserving `entry_node_ids` in the surviving node set.

**N full table scans per query**
`_get_node_consensus_metrics` called `get_all_edges()` once per candidate node. For 12 candidates, that was 12 full table scans. Fixed with a `cached_edges` parameter loaded once before the scoring loop.

---

## Performance Improvements (v6.6.x backported context)

These optimizations were developed alongside v6.7 and are part of the current release:

- **Batch node upserts:** All nodes from a compilation batch are written to SQLite in a single `executemany` and to Qdrant in a single HTTP call. Eliminates N×(embed + write) overhead per batch.
- **SQLite WAL mode:** `PRAGMA journal_mode=WAL; PRAGMA synchronous=NORMAL` enables concurrent reads during writes and reduces fsync overhead.
- **numpy-accelerated chunker:** Centroid rolling average and cosine similarity use numpy vectorized operations instead of pure-Python loops.

---

## What's Next

The core graph now enforces domain conflict arbitration and bounded consensus. The next phase will focus on:

- **Quantitative trade-off calculations:** Mathematically estimating area/power/latency penalties when recommending architectural patterns.
- **Multi-document conflict scoring:** Weighting `contradicts` edges by the number of sources on each side rather than treating all conflicts as equal.
- **Interactive conflict explorer:** Web UI tab showing all known `contradicts` edges with domain context and arbitration outcome.
