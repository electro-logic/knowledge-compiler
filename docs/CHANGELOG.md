# Changelog

All notable changes to Knowledge Compiler are documented here.
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).

---

## [7.15] — 2026-12-18

### Port to Ubuntu 26.04 / Python 3.14 / LM Studio, hosted extractors, extractor re-evaluation

The pipeline is unchanged; this release makes it run on current tools.

#### Added
- **OpenAI-compatible LLM and embedding clients** (`OpenAICompatClient`, `OpenAICompatEmbeddingModel`) for LM Studio and other OpenAI-compatible servers, carried over from `v8-experiment`.
  - `KC_LLM_PROVIDER` selects the backend.
  - `KC_EXTRACTION_MODEL`, `KC_REASONER_MODEL` and `KC_EMBEDDING_MODEL` set the defaults that `main.py`, the web UI, the benchmark and the RAG baseline read.
  - `lmstudio.env` sets everything in one line.
- **Parallel glossary extraction:** `KC_TERM_WORKERS` sends several terms at once through a thread-safe LLM cache. Results keep their glossary order. With 2 LM Studio slots it was 1.65× faster.
- **Hosted APIs:**
  - `KC_LLM_API_KEY_FILE` sends a bearer key read from a file, for example for DeepSeek;
  - `KC_EMBED_PROVIDER` / `KC_EMBED_BASE_URL` keep embeddings local;
  - `AnthropicClient` uses the official SDK with prompt caching;
  - `tools/claude_batch.py` runs extraction through the Message Batches API at half price, after a worst-case budget check.
- **`KC_LLM_REASONING_EFFORT`:** Gemma 4 needs `none`, or it spends the whole budget thinking.
- **Embedder guard:** the embedding client raises an error when the server answers with a different model than requested. LM Studio does that silently.
- README: a "How it works, in seven questions" section with Mermaid diagrams and real file excerpts, and a FAQ. The compiled `dataset_v7` artifacts are published as the `dataset-v7-compiled` release, so a build can skip LLM extraction.
- `tools/hybrid_rag_graph.py` and `logs/hybrid-eval-2026-12/`: RAG retrieval plus graph edges and linked files, compared with RAG and graph mode on 87 questions. Scored: hybrid 38/41, RAG 36/41, graph 15/41. Blind four-judge review of the 46 qualitative answers (DeepSeek, Fable 5.2, Gemini 4 Argon, Grok 4.7): every judge ranked hybrid > RAG > graph alone. The hybrid beat RAG on 12 questions and lost 2 overall.
- `docs/REBUILD_SPEC.md` (lessons and a plan for a rebuild) and `docs/FUTURE_IDEAS.md` (an executable formula layer, a physics formula graph, product directions).
- MIT `LICENSE`.
- `logs/extractor-eval-2026-12/`: seven extractors compared on the geometry glossary, with a blind per-relation review and the scripts that produced it.

#### Fixed
- Parallel requests now each fall back to `json_schema` when a server rejects `response_format=json_object`. Before, only the first did.
- HTTP errors from OpenAI-compatible servers include the server's reason.
- The startup model check now sends the API key.
- Docs no longer claim a build-time ontology validator (not called since v6.3) or a per-claim provenance trace (a `TODO` in `reasoning/evidence.py`, never built).

#### Changed
- `requirements.txt` rebuilt for Python 3.14. Added `openai`, `anthropic`, `pyyaml`, `jsonschema`, `sympy` and `pytest`.
- README, getting started, development, architecture glossary, PRD and performance notes updated for the new setup. The v7 model names remain where they describe the v7 runs.

---

## [7.13] — 2026-05-13

### Cross-pillar corpus expansion + ingestion-loop optimizations

v7.13 is a corpus-expansion release that adds the architectural surface area for future cross-pillar test questions, plus two optimizations to the ingestion loop that surfaced during the expansion work itself.

#### Added — corpus expansion

- **3 new natural-science subdomains** (`02_natural_sciences/04_quantum_physics/`, `02_natural_sciences/07_biochemistry/`) and **1 new applied-science subdomain** (`03_applied_sciences/02_electrical_engineering/05_nanoelectronics/`). Each subdomain ships with its own `_schema/domain_schema.json` inheriting from the parent pillar's schema, an empty `_meta/` directory, and a `glossary.md` populated alongside the atomic files.
- **22 new atomic files**:
  - `01.01.02.0445` Linearized State-Space Near Stable Equilibrium (linear algebra companion to the existing unstable variant `0444`).
  - `02.04.0001`–`02.04.0007` quantum physics: Wave Function, Quantum Tunneling, Heisenberg Uncertainty, Quantum Confinement, Quantum Harmonic Oscillator, Particle in a Box, Bohr Atomic Model.
  - `02.07.0001`–`02.07.0007` biochemistry: Enzyme, Enzyme-Substrate Complex, Michaelis-Menten Kinetics, Catalytic Efficiency, Saturation Kinetics, Hill Equation, Competitive Inhibition.
  - `03.02.05.0001`–`03.02.05.0007` nanoelectronics: MOSFET Threshold Voltage, Transconductance, Gate Oxide Tunneling, Subthreshold Operation, Near-Threshold Computing, FinFET Structure, Drain-Induced Barrier Lowering.
- **10 explicit cross-domain bridge edges** authored on the new atomics (no edits to existing atomics). 6 are strictly cross-pillar (different pillar prefix); 4 are cross-subdomain (same pillar, different subdomain) — both are tagged `cross_pillar` or `cross_subdomain` by the bridge-tier compiler at link time:
  - `02.04.0001` (wave function) → `depends_on` → `01.01.02.0425` (vector space) — **cross-pillar** (quantum → math)
  - `02.04.0005` (QHO) → `implements` → `01.01.02.0445` (stable state-space) — **cross-pillar** (quantum → math)
  - `02.04.0005` (QHO) → `similar_to` → `02.01.0035` (inverted pendulum) — cross-subdomain (quantum → mechanics, both natural sciences)
  - `03.02.05.0001` (V_T) → `depends_on` → `02.04.0004` (quantum confinement) — **cross-pillar** (nano → quantum)
  - `03.02.05.0003` (oxide tunneling) → `implements` → `02.04.0002` (quantum tunneling) — **cross-pillar** (nano → quantum)
  - `03.02.05.0005` (near-threshold) → `causes` → `03.01.01.0143` (latch regen loop) — cross-subdomain (nano → FPGA, both applied sciences)
  - `02.07.0001` (enzyme) → `depends_on` → `02.04.0007` (Bohr) — cross-subdomain (biochem → quantum, both natural sciences)
  - `02.07.0003` (MM kinetics) → `implements` → `01.01.02.0445` (stable state-space) — **cross-pillar** (biochem → math)
  - `02.07.0003` (MM kinetics) → `similar_to` → `03.01.01.0143` (latch regen loop) — **cross-pillar** (biochem → FPGA)
  - `02.07.0003` (MM kinetics) → `similar_to` → `02.01.0035` (inverted pendulum) — cross-subdomain (biochem → mechanics, both natural sciences)
- **Schema cascade**: `schemas/pillar_taxonomy.json` extended with `quantum_physics` and `biochemistry` under `02_natural_sciences.valid_domains`, and `nanoelectronics` under `03_applied_sciences.valid_domains`. New subdomain schemas inherit cleanly via `extends`.
- **Cross-pillar bridge playground** (committed early in v7.13's arc): 3 atomic files (`03.01.01.0143` latch regenerative loop, `02.01.0035` inverted pendulum, `01.01.02.0444` linearized state-space unstable) plus `dataset_v7/_meta/questions_playground_cross_pillar.md`. These were the seed material for the corpus expansion's bridge inventory.
- **Notes on relation type mapping**: the schema's canonical `valid_relation_types` does not include `analog_of`, `instance_of`, or `governed_by`. The expansion uses `similar_to` for analogs (no `causality_type`), `implements` for instance-of (causality_type: hard), and `depends_on` with explicit reasoning for governance relations.

#### Added — ingestion optimizations

- **`llm_client.check_ollama_gpu_residency`** ([`llm_client.py`](../llm_client.py)): pre-flight check that warm-loads named Ollama models, queries `/api/ps`, and prominently warns on partial CPU offload. Wired into [`main.py`](../main.py) before the ingestion phase so any partial-offload condition surfaces immediately rather than after a multi-minute slow extraction run. Threshold: any model with `size_vram / size < 0.99` is flagged. Background: phi4:14b under VRAM pressure can land 60% on CPU and run 5-10× slower without any user-visible signal in the existing logs ([`docs/performances.md`](performances.md) §"Phi4 CPU-offload").
- **Per-term glossary cache** ([`graph/compilation_cache.py`](../graph/compilation_cache.py) + [`cli/ingestion.py`](../cli/ingestion.py)): replaces the whole-file cache invalidation pattern for glossary files. Each `**Term**: definition` line is hashed independently; only changed terms re-extract via single-term LLM calls. The first run on a modified glossary populates the term cache (cost similar to whole-file extraction). Subsequent single-line edits cost ~3-5 sec instead of 5-10 min for a 30-term glossary. Backed by a parallel `{glossary_stem}.terms.json` artifact alongside the existing `.kir.json`.
- **`docs/performances.md`** ([`docs/performances.md`](performances.md)): retrospective on the ingestion-loop hot paths surfaced during the v7.13 work — glossary cache invalidation, `_is_deterministic_path` rebuilding the node-id map per cache-miss file, `Canonicalizer.check_alias_conflicts` O(N²) pattern, per-file Qdrant upserts. The glossary-cache fix in this release addresses the dominant cost; the others remain documented for future work.

#### Added — review tooling

- **`tools/side_by_side_review.py`** ([`tools/side_by_side_review.py`](../tools/side_by_side_review.py)): per-folder markdown generator that pairs graph-mode and RAG-mode answers from `logs/v7.12/eval/*.json` and `logs/v7.13_validation/rag/*.json`. Used for manual review of the v7.13-validation comparison (where graph mode and RAG mode diverged on 2 questions). Output at `logs/v7.13_validation/side_by_side/` with an index file.

#### Schema cascade summary

| Change | File |
|---|---|
| Add `quantum_physics`, `biochemistry` to `02_natural_sciences.valid_domains` | [`schemas/pillar_taxonomy.json`](../schemas/pillar_taxonomy.json) |
| Add `nanoelectronics` to `03_applied_sciences.valid_domains` | [`schemas/pillar_taxonomy.json`](../schemas/pillar_taxonomy.json) |
| New subdomain schema (extends natural sciences) | `dataset_v7/02_natural_sciences/04_quantum_physics/_schema/domain_schema.json` |
| New subdomain schema (extends natural sciences) | `dataset_v7/02_natural_sciences/07_biochemistry/_schema/domain_schema.json` |
| New discipline-level schema (extends applied sciences) | `dataset_v7/03_applied_sciences/02_electrical_engineering/_schema/domain_schema.json` |
| New specialty-level schema (extends electrical engineering) | `dataset_v7/03_applied_sciences/02_electrical_engineering/05_nanoelectronics/_schema/domain_schema.json` |

#### Linter / audit / relink results post-expansion

- `tools/yaml_linter.py`: 163/163 pass (152 atomic files + 11 glossaries). 4 informational warnings on the playground sprint atomics' `context_scope` strings (cross-pillar bridges authored before the canonical-context lint check existed); these are not modified per anti-goals.
- `tools/corpus_audit.py`: 152 atomic files, 152 unique node IDs, 319 relation references, 0 dangling targets, 0 body-length warnings, 0 missing context_scope, 0 spurious causality_type on `similar_to`, 0 below-threshold confidence.
- Graph state after relink: **464 nodes, 674 edges** (from 376/554 pre-expansion). Net delta: +88 nodes, +120 edges — corresponds to the 22 new atomics plus their relations and the new glossary nodes.

#### Out of scope (deferred)

- No new test questions. Question authoring is a separate sprint, designed against the post-expansion corpus state.
- No graph-vs-RAG comparison run on the new corpus. The v7.13-validation comparison from the earlier closing-work sprint stands; rerunning it against the expanded corpus is a separate design question.
- No edits to existing atomic files. The 9 cross-pillar bridges all live on the new atomics; the existing 130 atomic files (post-playground sprint) and the 3 playground bridge-target atomics are unchanged.

---

## [7.12] — 2026-05-12

### Diagnostic-Led Simplification — remove the intent-aware direction machinery

v7.11 deferred an intent-classifier rewrite after two prompt-engineering iterations diverged in opposite directions ([`logs/v7.11/phase2_revert.md`](../logs/v7.11/phase2_revert.md)). v7.12 stepped back and ran three Phase 0 diagnostics to decide architecturally rather than iterate on prompts a third time:

- **Phase 0a** ([`logs/v7.12/phase0a_natural_taxonomy.md`](../logs/v7.12/phase0a_natural_taxonomy.md)) — Read all 82 queries cold. Surfaced 5 distinct behavioural categories (numeric_computation 41.5% / conceptual_property 25.6% / mechanism_chain 15.9% / comparison_judgment 11.0% / failure_diagnosis 6.1%). No single category dominates. The corpus does have intent diversity.
- **Phase 0b** ([`logs/v7.12/phase0b_distinguishability.md`](../logs/v7.12/phase0b_distinguishability.md)) — Forced-choice test: 10 query pairs across category boundaries, 1-sentence definitions per label, order-swapped to control for position bias. **phi4 scored 40/40 = 100%.** The model can classify when given crisp definitions and a binary choice. v7.11's "model is unstable" diagnosis was incomplete; v7.10's open-set 4-label-no-defs prompt was the actual failure point.
- **Phase 0c** ([`logs/v7.12/phase0c_direction_value.md`](../logs/v7.12/phase0c_direction_value.md)) — Ran 10 queries spanning all 5 categories twice via a temporary `KCQ_DIRECTION_OVERRIDE` env-var. Numeric pass identical in both directions (4/4 either way). `forward ⊂ both` for every query's trace edge set (bidirectional adds, never replaces). Forward never wins on correctness; only on edge count (115.3 vs 233.7 avg). Per the prompt's decision rule, edge savings at zero correctness benefit doesn't count as a win.

**Decision** ([`logs/v7.12/phase1_decision.md`](../logs/v7.12/phase1_decision.md)): Outcome C — remove the intent-direction machinery. The categories are real and the classifier could work, but direction selection adds no measurable correctness value on this corpus. v7.11's effective behaviour (every query → `"both"` because every query collapsed to `root_cause`) is now the explicit code.

#### Removed
- **`reasoner.py:_analyze_query`** — `intent` field dropped from the analysis LLM JSON spec. `_coerce_analysis` no longer normalises intent. Error-fallback dict no longer carries intent. Module docstring rewritten for v7.12.
- **`reasoner.py:ask`** — per-intent direction selection (`"both" if intent == "root_cause" else "forward"`) replaced with the literal `"both"`. `intent` variable + result-dict-passing removed. Trace-callback's `intent` key dropped. The result dict's `"intent"` key is kept as a backward-compat stub (`"removed_in_v7.12"`).
- **`reasoning/law_enforcer.py:enforce`** — `intent` positional parameter removed from public API. `_is_hardcoded_violation`'s Law 1 (`causes` edges must originate from rank ≤ 1 nodes) is now unconditional. Behaviorally equivalent to v7.11 because every v7.11 query had `intent == "root_cause"`.
- **`extraction/prompt_templates.py:get_reasoning_intent_prompt`** — method removed (had no callers).
- **`domain_prompts.json:reasoning.intent_analysis_prompt`** — key removed (was unused; reasoner used an inline prompt).
- **`tools/analyze_evaluation.py`** — `_intent_label()` helper, intent-distribution folder line, "Intent classified as:" per-question line, and the "every question classified as X intent" surprise-detection branch all removed.
- **`graph/compilation_cache.py`** — docstring + `_compute_compilation_version` docstring no longer reference the orphan `intent_analysis_prompt`.
- **`ui/chat_view.py`** — intent badge only renders for legacy known labels; v7.12 stub doesn't emit a chip. Intro message updated from "intent-aware" to "bidirectional graph traversal".

#### Changed
- **`reasoner.py:ask`** — traversal direction hardcoded to `"both"` (was `"both" if intent == "root_cause" else "forward"`). Comment block updated to record the v7.12 simplification rationale.
- **`reasoning/law_enforcer.py:_is_hardcoded_violation`** — Law 1 comment block updated; the rule is now an unconditional graph-edge constraint rather than an intent-gated one.

#### Measurement against [`logs/v7.11/BASELINE.md`](../logs/v7.11/BASELINE.md)

| Metric | v7.11 | v7.12 | Δ |
|---|---:|---:|---:|
| Numeric pass | 32/32 | **32/32** | 0 |
| Keyword pass | 4/6 | **4/6** | 0 |
| Pass/fail transitions | n/a | **0** | — |
| Unit-match: match | 31/32 | 31/32 | 0 |
| Unit-match: mismatch | 1/32 | 1/32 | 0 |
| Graph nodes / edges | 314/457 | 314/457 | 0 |
| Edges/query (fpga) | 72.8 | 85.6 | +12.8 |
| Edges/query (math folders avg) | ~312 | ~314 | +2 |
| Intent distribution | 100% root_cause (collapsed) | n/a (field stubbed) | machinery removed |

Edges/query drift is a side effect of dropping the `intent` field from `_analyze_query`'s JSON spec — the shorter prompt yields a slightly different (still deterministic) entity list from phi4, which shifts the entry-node set. Synthesis is robust: zero pass/fail transitions across 82 queries despite per-query entry-node deltas of ±2–10 nodes (with five outliers up to ±287 edges). See [`logs/v7.12/BASELINE.md`](../logs/v7.12/BASELINE.md) §"Why edges/query moved".

#### Measurement
- [`logs/v7.12/BASELINE.md`](../logs/v7.12/BASELINE.md) — TL;DR, Phase 0 evidence summary, per-folder breakdown, transitions, architectural delta, carryover list.
- [`logs/v7.12/eval/`](../logs/v7.12/eval/) — 6-folder report-JSONs. 72-minute total runtime (vs v7.11's 86 min — savings from the analysis-prompt being shorter and from caching).

#### Known follow-ups (v7.13 territory, not in this commit)
- **MECH-Q4 cosmetic Final-Answer block** — persists across v7.10–v7.12 prompts; smoke-tested in this baseline (MECH-Q4 emitted `value: 0.85 unit: "dimensionless"` on a qualitative question). Three prompt iterations have not closed this. Next attempt should be **synthesis-side post-processing** (strip the YAML block when prose has no numeric tokens and no unit literal), not more prompt engineering.
- **Cleanup persistence** — cold rebuild → 266/436 transiently; `--keep-graph` link phases restore 314/457. Documented in v7.11 as canonical state. v7.13 could persist merge decisions to a sidecar.
- **Full SymPy dimensional analysis** — Tier 1 + Tier 2 string-level comparison stays; structural `N = kg·m/s²` recognition deferred.
- **Future intent-aware traversal** — if a future corpus reverses Phase 0c's `forward ⊂ both` invariant, the rebuild starting point is documented in `logs/v7.12/phase0[abc]_*.md`.

---

## [7.10] — 2026-05-12

### Carryover Cleanup Sprint — closes v7.8 + v7.9 debts

LIN-Q25 directionality fix is the architectural centerpiece. v7.9's intent-comparison fix made the comparison work as written but wrongly limited every root_cause-classified query (= the entire corpus, per phi4) to backward-only BFS, dropping forward edges some "shape-of-X" questions need. v7.10 replaces backward-only with bidirectional union; the v7.8 GEO-Q3 prompt-follow flake is also closed via header anchor sharpening; cache-key narrowing eliminates the 52-min glossary recompile cost from synthesis-prompt iterations. Headline against `logs/v7.9/BASELINE.md`: numeric 30/32 → 32/32 (GEO-Q3 + LIN-Q25 recover), keyword 5/6 → 4/6 (VEC-Q21 reverts to v7.8-era state as predicted in Phase 0).

#### Added
- **`tools/_score_helpers.py:_compare_units`** (Phase 4) — string-equality unit comparison after `.strip().lower()`. Returns one of `match | mismatch | expected_missing | extracted_missing`. WARN-only; never blocks pass/fail (value tolerance controls).
- **`unit_match` field** in eval JSON records (numeric questions only). Threaded through `cli/query_runner.py`, `tools/rescore_evaluation.py`, `tools/analyze_evaluation.py` (per-question + folder-level summary), and `ui/review_view.py` (caption beneath auto-result).
- **`logs/v7.10/phase0_direction_flips.md`** — Phase 0 regression-case identification. Documents the all-root_cause intent finding and the LIN-Q25 / VEC-Q21 risk pair.
- **`logs/v7.10/BASELINE.md`** — TL;DR headline + three transition cases + per-folder pass + edges-per-query + unit-match distribution.
- **`logs/v7.10/EVALUATION.md`** — per-folder analyzer output for the 6-folder re-baseline.

#### Changed
- **`reasoner.py:110`** (Phase 3) — `direction = "both" if intent == "root_cause" else "forward"`. Root_cause queries get bidirectional union; other intents default to forward-only. Replaces v7.9's `"backward" if intent == "root_cause" else "both"`. Restores forward-edge propagation (LIN-Q25's eigenvector → span edge) while keeping the structural distinction for future non-root_cause intents.
- **`graph/compilation_cache.py:_compute_compilation_version`** (Phase 1) — narrowed to hash `domain_prompts.json` with the `reasoning` subtree removed, plus `ir/schema.py`. Synthesis edits no longer invalidate compiled artifacts. Verification: synthesis edit produces unchanged hash (`a54537...`); extraction edit changes it (`805fc4...`).
- **`domain_prompts.json:reasoning.synthesis_instructions[5]`** (Phase 2) — rule 6 extended with: (e) header is mandatory and verbatim, must appear on its own line immediately before the fenced YAML block; a qualitative-question worked example (prose only, no block); an anti-pattern showing a bare YAML block without header.
- **`tools/_score_helpers.py:score_numeric`** (Phase 4) — return signature widened from 4-tuple to 5-tuple to include `unit_match`. Callers in `cli/query_runner.py` and `tools/rescore_evaluation.py` updated.
- **`tools/analyze_evaluation.py`** — per-question block now shows `Unit match: <verdict>` when present; folder summary gains `Unit match (numeric, WARN): N match, M mismatch, ...` line. Backward-compatible with legacy JSONs lacking the field.
- **`ui/review_view.py`** — numeric detail block adds a `Unit match (WARN-only): <verdict>` caption beneath the auto-result metric.
- **`dataset_v7/01_formal_sciences/01_mathematics/02_linear_algebra/_meta/questions.md`** — SUP-VEC7 backfilled with `> expected_unit: scalar`. All 32 numeric questions now have `expected_unit` populated.
- **`main.py:138`** (Phase 5) — `--rebuild` deprecation help string updated from "Will be removed in v7.8.0." to "Slated for removal in v8.0." Matches docs/getting_started.md and docs/development.md, which were updated in the pre-v7.10 docs polish sprint.

#### Fixed
- **GEO-Q3 case-2 prompt-follow flake** (Phase 2a) — the synthesis LLM no longer drops the `### Final Answer` header. v7.10 baseline extracts 5.0 via yaml_block; v7.9 was extracting 30.0 from "30°" via regex fallback.
- **LIN-Q25 backward-only regression** (Phase 3) — bidirectional union for root_cause queries restores the eigenvector → span forward edge. v7.10 baseline extracts 0.0; v7.9 was extracting 1.0 from a conflation of "eigenvector span" (1D) with "eigenvector image" (0D for an eigenvalue-0 eigenvector).
- **52-minute glossary recompile on synthesis edits** (Phase 1) — synthesis-prompt iterations no longer trigger non-deterministic artifact invalidation. One-time cost: the v7.10 first build (~52 min) absorbs the hash-algorithm change.

#### Measurement
- **`logs/v7.10/canary/`** — Phase 2c two-folder canary (mechanics + geometry_and_topology). GEO-Q3 header present and passing; mechanics MECH-Q4 still emits a cosmetic junk block (no scoring impact).
- **`logs/v7.10/eval/`** — Phase 6 6-folder re-baseline. 32/32 numeric + 4/6 keyword. Three pass/fail transitions documented.

#### Known follow-ups (v7.11 territory, not in this commit)
- **MECH-Q4 cosmetic block** — Phase 2b sharpening was partial; pure-qualitative MECH-Q4 still emits `value: 1.0`. One more prompt iteration should close it.
- **SymPy unit algebra** — the two v7.10 unit-mismatches ("units²" vs "units"; "m³" vs "m\*\*3") would resolve under dimensional-equivalence comparison. v7.10 ships with string-equality only by design.
- **Intent classifier always returns root_cause** — the four-way taxonomy is doing no traversal work on this corpus. v7.11 will look at this alongside the Epistemic Schema Split.

#### Anti-goals (held)
- No corpus content changes (atomic files untouched, 314 nodes / 457 edges unchanged).
- No traversal-knob retuning (`TIER_DECAY` and `gap_threshold` from v7.9 unchanged).
- No SymPy unit algebra in v7.10.
- No CHANGELOG historical corrections (committed v7.8.0 references stay as historical record).

#### Files touched
MODIFIED: `reasoner.py`, `graph/compilation_cache.py`, `domain_prompts.json`, `tools/_score_helpers.py`, `cli/query_runner.py`, `tools/rescore_evaluation.py`, `tools/analyze_evaluation.py`, `ui/review_view.py`, `main.py`, `dataset_v7/01_formal_sciences/01_mathematics/02_linear_algebra/_meta/questions.md`, `docs/CHANGELOG.md`, `docs/release notes.md`, `docs/ROADMAP.md`, `docs/development.md`, `docs/architecture_glossary.md`.
NEW (artifacts): `logs/v7.10/{phase0_direction_flips.md, canary/, eval/, EVALUATION.md, BASELINE.md}`.

---

## [7.9] — 2026-05-12

### Bridge-aware traversal — adaptive entry-node selection + per-tier BFS decay

The v7.7 baseline diagnosed three traversal-layer over-traversal problems: a hardcoded `[:10]` entry-node cap regardless of score distribution, uniform `0.9^depth` BFS decay regardless of `bridge_tier`, and an intent-dict-comparison bug that silently disabled the backward-BFS branch for `root_cause` queries. v7.9 fixes all three. Headline measurement against `logs/v7.8/BASELINE.md`: numeric 31/32 → 30/32 (the 1-question regression is GEO-Q3, a known-flaky synthesis prompt-follow case where the LLM occasionally drops the `### Final Answer` header — the answer body still contains `value: 5.0` and Phase 3's trace correctly anchors on sine/cosine/tangent edges instead of v7.8's Newton's-law contamination); keyword 4/6 → 5/6 (VEC-Q21 recovered); BRG-Q1 cross-pillar bridge survives at 49.0/49.0; math edges/query down 17-28%; FPGA edges/query down 74%.

#### Added
- **`reasoning/traversal.py:_select_entry_nodes`** (Phase 2) — adaptive entry-node selection. Keeps every candidate whose score is within `gap_threshold=0.25` of the top score, bounded by `min_keep=3` / `max_keep=15`. Replaces the fixed `[:10]` slice that was the worst of both worlds (over-traversal on math hub queries with tight score clusters, under-traversal on FPGA queries with sharp drop-offs). FPGA queries now keep 3-7 anchors; math queries keep up to 15.
- **`reasoning/traversal.py:TIER_DECAY`** (Phase 3) — per-`bridge_tier` BFS decay table. `same_subdomain: 0.95` (was 0.9; deeper into same domain should propagate further), `cross_subdomain: 0.80`, `cross_pillar: 0.65` (strong attenuation; semantic jump). At depth 4 this changes cross_pillar from 0.66 to 0.18 (73% suppression) while same_subdomain rises from 0.66 to 0.815. The BRG-Q1 sine→inclined-plane bridge stays well above 0.5 at depth 1-2 even with the new cross_pillar decay, so cross-domain composition survives.

#### Changed
- **`reasoner.py:_coerce_analysis`** (Phase 0a/b) — Coerce the intent field to a string in case `_analyze_query` returns it as a dict. v7.9 Phase 0a diagnostic confirmed phi4 returns intent as a single-key dict whose KEY is the label and whose VALUE is a sentence-long description (`{"root_cause": "A setup time violation occurs when..."}`). Without coercion the check at `reasoner.py:110` `intent == "root_cause"` was always False — every query took the bidirectional BFS branch instead of the backward sweep `root_cause` questions need. Fix takes the first key when intent is a dict; defaults to "explanation" when None; str-coerces anything else. cli/query_runner.py already did the same coercion for the JSON report path; the two normalizations are now consistent.
- **`graph/sqlite_store.py:get_decayed_subgraph`** — gains an optional `decay_by_tier: Dict[str, float]` parameter. When supplied, per-edge decay is looked up by the edge's `bridge_tier` column (populated since v7.6.2) with a defensive fallback to the scalar `decay_factor`. Backward compatible: callers passing None get the legacy uniform behaviour.

#### Fixed
- **Intent-dict comparison silently disabling backward-BFS** for `root_cause` queries (predates v7.6.6). Identified in the v7.7 baseline defects-surfaced section; Phase 0a confirmed the actual shape; Phase 0a/b fix coerces the dict to its first-key string. End-to-end effect on the 6-folder eval: math edges/query drop ~50 (Phase 0 alone), FPGA edges/query drop ~86 (155→69).

#### Measurement
- **`logs/v7.9/sanity/`** — Phase 0 only baseline (31/32 num + 5/6 kw). GEO-Q3 recovered, LIN-Q25 regressed (a question whose correct answer relied on bidirectional BFS — the prompt anticipated this case, queued for v7.10 directionality refinement).
- **`logs/v7.9/phase2/`** — Phase 2 only baseline (31/32 num + 5/6 kw). FPGA entry-pool narrowed to 6.9 avg; math entry-pool widened to 14.5 avg (hitting max_keep=15 because hub scores cluster within gap_threshold).
- **`logs/v7.9/eval/`** — combined Phase 2 + Phase 3 baseline. 30/32 num + 5/6 kw. The −1 numeric is GEO-Q3 case-2 flake; the +1 keyword (VEC-Q21) carries through.
- **`logs/v7.9/EVALUATION.md`** — per-folder analyzer output + cross-folder aggregates.
- **`logs/v7.9/BASELINE.md`** — headline comparison with the three-option review framing.

#### Known follow-ups (v7.10 territory, not in this commit)
- **GEO-Q3 case-2 flake** — synthesis LLM intermittently drops the `### Final Answer` header. Right value (5.0) is in the YAML block every time; the parser anchor misses when the header is missing. Two viable fixes: strengthen rule 6 of `domain_prompts.json` with stronger few-shot anchoring, OR relax the parser to accept yaml blocks without the header anchor. The first is safer (no false-positive risk from arbitrary yaml blocks in answers).
- **LIN-Q25 directionality regression** — Kernel Geometry Check question now answers wrongly because Phase 0's backward-BFS removed an edge the v7.8 bidirectional sweep was using. The intent classifier should distinguish "what is the shape of X" (needs both directions) from "why does X happen" (backward). Out of scope for v7.9 traversal-tuning; v7.10 will look at intent-aware direction selection.
- **Math edges/query at ~250** — below the v7.9 plan's target of 150-220 for math. The gap_threshold=0.25 was iteratable to 0.15 per the plan's allowance, deferred so v7.9 ships with the conservative parameter and v7.10 can sweep if needed.

#### Anti-goals (held)
- No synthesis prompt changes (rule 6 unchanged from v7.8).
- No corpus changes (314 nodes / 457 edges unchanged from v7.8).
- No graph store schema changes (uses existing `bridge_tier` column).
- No new edge or relation types.
- No consensus weight changes (60/40 consensus/similarity split stays).
- No deterministic glossary loader (separate sprint).

#### Files touched
MODIFIED: `reasoner.py`, `reasoning/traversal.py`, `graph/sqlite_store.py`, `docs/CHANGELOG.md`, `docs/release notes.md`, `docs/ROADMAP.md`, `docs/development.md`.
NEW (artifacts): `logs/v7.9/{sanity,phase2,eval,}/...`, `logs/v7.9/EVALUATION.md`, `logs/v7.9/BASELINE.md`.

---

## [7.8] — 2026-05-11

### Structured Final Answer block — closes the v7.7-baseline extraction-artifact gap

The v7.7 baseline measurement found that **21 of 32 numeric FAILs** were not reasoning failures at all: the regex extractor grabbed the FIRST signed number in the answer text, which on a question like ANA-Q1 ("distance between (1, 2) and (4, 6)") was the `1` from the coordinate echo, not the `5` from the prose conclusion. v7.8 replaces the regex-on-prose strategy with a structured contract: the synthesis LLM emits a fenced YAML block, and the parser reads `value` directly. Both the live `--report-json` path and the post-hoc rescore tool import from a single shared scorer module, so the two paths can never drift again.

#### Added
- **`domain_prompts.json:reasoning.synthesis_instructions[5]`** — rule 6 (FINAL ANSWER BLOCK) requires the synthesis LLM to end any numeric-answer response with a `### Final Answer` section containing a fenced YAML block: `value: <bare float>` and `unit: "<SymPy-parseable string>"`. Omitted for qualitative questions.
- **`tools/_score_helpers.py`** — single source of truth for scoring. Exposes `extract_from_yaml_block`, `score_numeric` (4-path chain: `yaml_block → yaml_malformed → marker → regex → no_match`), and `score_keyword`. `yaml_malformed` is surfaced explicitly (does NOT silently fall through to regex) so the analyzer can flag prompt-iteration candidates.
- **`tools/strip_extraction_patterns.py`** — one-shot migration tool with mandatory `--dry-run`. Removes obsolete `> extraction_pattern: ...` annotations from `dataset_v7/**/_meta/questions*.md` and the `extraction_pattern` key from every `must_compute` block in `test_matrix*.json`. Applied: 38 `.md` lines + 37 JSON keys across 9 files. Dry-run discipline taken from the v7.6.6 sweep_context_scope lesson.

#### Changed
- **`cli/query_runner.py`** — live `--report-json` scoring now delegates to `tools._score_helpers`. The per-question record gains `extracted_unit` (set when the YAML-block path supplied one) and `scoring_method` is populated at write time, so `rescore_evaluation.py` is unnecessary for v7.8+ JSONs.
- **`tools/rescore_evaluation.py`** — duplicate scoring logic removed; imports from `tools._score_helpers`. The CLI summary table gains `yaml_block` and `yaml_malformed` columns. Kept for re-scoring legacy (pre-v7.8) JSONs.
- **`tools/analyze_evaluation.py`** — per-folder section now includes a `Scoring methods (numeric):` line; per-question result block shows `extracted_unit` alongside the extracted value when the YAML path supplied one. Auto-init header derives the version label from the parent directory (`logs/v7.8/EVALUATION.md` → "# v7.8 Evaluation") instead of hard-coding "v7.7 Baseline".
- **`ui/review_view.py`** — numeric detail panel renders `extracted_value` + `extracted_unit` in the same Extracted metric, with the `scoring_method` surfaced as a tooltip.
- **`dataset_v7/**/_meta/test_matrix*.json`** — five `schema_notes.must_compute` description strings rewritten to point at the Synthesis Contract instead of the obsolete `extraction_pattern` regex.
- **`docs/dataset.md`** — Benchmark Question Format example no longer carries `> extraction_pattern: ...`. New Synthesis Contract subsection documents the YAML block as a synthesis-side requirement.
- **`docs/development.md` §9** — "Rescore post-hoc" renamed to "Scoring chain"; documents the 4-path strategy and the shared `_score_helpers` module.

#### Removed
- **`extraction_pattern` annotations** — 38 lines stripped from `_meta/questions*.md`, 37 keys stripped from `test_matrix*.json`. The parser no longer reads them; leaving them in place would be a footgun (stale patterns silently re-introducing the v7.7 coordinate-echo artifact).
- **`tools/rescore_evaluation.py:_score_numeric` / `_score_keyword` / `_extract_after_marker` / `_try_number_from_segment`** — moved to `tools/_score_helpers.py`. The rescore CLI is now a thin wrapper.

#### Migration notes
- **One-time glossary recompile.** Editing `domain_prompts.json` invalidates `graph/compilation_cache._compute_compilation_version()` (which hashes the full file), forcing every glossary scope to re-extract on the first v7.8 run. ~5–6 min per scope, ~45 min total on this corpus. Amortised across all subsequent runs.
- **Stale manual reviews.** `logs/v7.7_baseline/manual_reviews.json` keys answer-text-derived state that changes after v7.8 ships; the file is moved to `manual_reviews_pre_v7_8.json.bak` to preserve history without misleading the Web UI.

#### Anti-goals (held)
- No traversal, reasoner, or graph-store changes. v7.7's bridge-aware traversal is still planned (not shipped); perturbing it would conflate two changes in the measurement.
- No corpus content changes (atomic .md files untouched).
- No SymPy unit normalization — comparison is string equality this sprint. Unit normalization is v7.10 territory.

#### Files touched
NEW: `tools/_score_helpers.py`, `tools/__init__.py`, `tools/strip_extraction_patterns.py`.
MODIFIED: `domain_prompts.json`, `cli/query_runner.py`, `tools/rescore_evaluation.py`, `tools/analyze_evaluation.py`, `ui/review_view.py`, `docs/dataset.md`, `docs/development.md`, `docs/CHANGELOG.md`, `docs/release notes.md`, `docs/ROADMAP.md`, all `dataset_v7/**/_meta/questions*.md` and `test_matrix*.json` with numeric questions.

---

## [Web UI v6.9] — 2026-05-08

### Manual Review tab — qualitative review tooling for the v7.7 baseline

Pure UI sprint. Adds a fourth tab to the dashboard that lets the user step through every question from `logs/v7.7_baseline/raw/*.json` one at a time, capture verdict + score + tags + notes, and persist judgments to `logs/v7.7_baseline/manual_reviews.json`. Engine, traversal, reasoner, and data-layer code are unchanged.

#### Changes
- **`ui/review_view.py`** added. Single public entry point `render_review_tab(nodes_data)`. Layout: left sidebar with progress meter, filters (reviewed/pending, folder, numeric/qualitative, **auto-result PASS/FAIL**), and clickable question list; detail panel with header, question text, expected vs. extracted (numeric only), answer, collapsed trace details, "Show entry nodes in graph" button, and a "Your review" form (verdict buttons, 0–5 score slider, predefined-tag multiselect plus free-text custom tag, notes textarea, and Save & Next / Next / Clear actions).
- **Persistence:** atomic writes (`.tmp` + `replace`) to `logs/v7.7_baseline/manual_reviews.json`. Records `evaluation_run`, `git_commit`, `reviewer` (defaults to `$USER`), `last_updated`, and a `reviews` map keyed by `<file_stem>::<question_id>` composite key (question IDs are not globally unique — `Q9` appears in both `complex_analysis.json` and `linear_algebra.json`). Each review record stores its bare `question_id` for traceability. Missing keys = unreviewed.
- **`web_ui.py`** wires the new tab into both the fullscreen branch and the split-layout branch, bumps the sidebar caption from `v6.8` to `v6.9 · Grounded Authority Engine`, and renames the existing `Fullscreen Graph` toggle to `Hide Chat Panel` (key=`hide_chat`) — same behaviour, accurate label, now usable from any tab. Existing v6.8 tabs are unchanged.
- **Adaptive detail layout.** Outer ratio bumped from `[1, 3]` to `[1, 4]` to give the detail panel more horizontal space. When chat is hidden the detail panel splits internally `[3, 2]` so question content sits next to the review form (everything visible without scrolling); when chat is visible the form stacks below. Verdict buttons render as a 2×2 grid in the form column to keep labels readable in the narrower 40% slot.
- **In-tab "◀ Hide chat / ▶ Show chat" button** at the top of the Manual Review tab uses an `on_click` callback to flip the same `hide_chat` session-state key — sidebar toggle and in-tab button stay in sync (callbacks fire before widgets re-instantiate, the only legal way to mutate a widget-bound key).
- **Outcome filter (All / PASS / FAIL)** in the question-list sidebar restricts to numeric questions matching `passes_numeric_check`. Implicitly hides qualitative questions when PASS or FAIL is selected.
- **`.gitignore`** ignores `logs/v7.7_baseline/manual_reviews.json` (and its `.tmp` companion). Review data is user-generated and committed by the user when ready.
- **`.streamlit/config.toml`** added with `fileWatcherType = "poll"`. Workaround for `OSError: [Errno 28] inotify watch limit reached` on this machine — the kernel limit (`fs.inotify.max_user_watches = 65536`) is being saturated by other watchers (e.g. IDE indexers). Polling adds modest CPU overhead but keeps auto-reload-on-save without requiring a sudo sysctl bump. Permanent system-side alternative documented inline in the file.
- **"Show entry nodes in graph"** button reuses the v6.8 graph view's `focus_target` + `highlight_nodes` session-state mechanism — no graph-view changes required.

#### Anti-goals (held)
- No engine / traversal / reasoner changes.
- No LLM-as-judge or pre-populated verdicts (would bias review).
- No corpus modification triggered from review actions.
- No multi-reviewer permissions model.
- No auto-advance except on explicit Save & Next.

#### Deferred to v6.10
- Bulk action: "skip all extraction artifacts" — auto-mark numeric questions whose answer text contains the expected value as `Correct` + tag `extraction artifact`. The v7.7 baseline already shows 21/32 numeric FAILs are extraction artifacts (regex grabbed the first numeral in the question's coordinate echo), so this would clear ~25% of the corpus in one click.

#### Files touched
NEW: `ui/review_view.py`, `.streamlit/config.toml`.
MODIFIED: `web_ui.py`, `.gitignore`, `docs/CHANGELOG.md`, `docs/ROADMAP.md`.

---

## [Tooling: v7.7 baseline evaluation] — 2026-05-08

### Pipelined evaluation infrastructure + first full corpus measurement

Not a tagged release — the corpus and runtime don't change. This entry documents the evaluation tooling added in preparation for v7.7, and the headline numbers from the first full corpus measurement. Web UI v6.9 (Manual Review tab) is the qualitative-review companion to this work.

#### Changes
- **`cli/query_runner.py`** — new `parse_questions_md()` recognises both `# --- ID: Topic ---` (one Q per header) and `# --- Topic N: Title ---` (N Qs per topic) header formats, joins multi-line question text, and attaches `> expected_value: ...`-style annotation lines to the preceding question. Replaces the prior one-liner that treated every non-comment line as a question (a bug v7.6.5 BASELINE flagged but couldn't fix in scope).
- **`main.py --report-json <path>`** — when set with `--batch`, emits a structured per-question JSON document with intent, entry nodes, traversed edges (with `bridge_tier` from the SQLite store), citations, synthesis text, compute time, numeric pass/fail, and (after rescore) `scoring_method`. Sample output in `logs/v7.7_baseline/raw/`.
- **`tools/analyze_evaluation.py`** — reads a single `--report-json` JSON; emits either a per-folder markdown section appended to `EVALUATION.md` or a 2–3 sentence checkpoint summary. Surfaces `scoring_method` in each per-question block; splits the folder header counts into numeric / keyword / qualitative.
- **`tools/finalize_evaluation.py`** — reads every JSON in a directory and appends cross-folder aggregates to `EVALUATION.md`: headline numbers, per-category and per-folder pass-rate tables, bridge-tier usage (corpus vs evaluation), and graph coverage gaps (nodes never reached, edges never fired).
- **`tools/rescore_evaluation.py`** — 3-path scoring applied post-hoc to existing JSONs: `expected_value` None → `is_numeric=False`, no scoring; number → try `**Answer:**`/`**Result:**` marker extraction first (windowed 250 chars), fall back to whole-answer regex; string → case-insensitive substring match. Adds `scoring_method` ∈ {marker, regex, keyword, no_match, none}. Bumped pass count from 8 (loose-regex first-match) to 15 of 32 numeric questions.

#### Headline measurement (commit `a547232`)
- 82 questions across 6 folders (mechanics → analytic_geometry → geometry_and_topology → complex_analysis → fpga → linear_algebra), evaluated in that order with explicit checkpoints between folders so the user could review while later folders ran.
- **Numeric pass rate: 11/32 (34%)**. **Keyword pass rate: 4/6**.
- BRG-Q1 (the cross-pillar test) passed at 49 N. Its trace touched **9/9 cross-pillar edges and 19/19 cross-subdomain edges** — the entire bridge inventory was visited and the synthesised answer correctly used `F = mg·sin(30°)`.
- Bridge tier usage in evaluation: 91.4% / 5.7% / 2.9% (corpus 93.2% / 4.2% / 2.6%) — bridges roughly proportional, slightly cross-heavy.
- Graph coverage: 78 of 314 nodes never reached during evaluation; 10 of 455 edges never fired.
- Full document: [logs/v7.7_baseline/EVALUATION.md](../logs/v7.7_baseline/EVALUATION.md).

#### Issues surfaced (out of scope for this sprint)
- **Reasoner intent comparison broken.** `_analyze_query` returns intent as a 4-key dict (`root_cause` / `fix` / `alternative` / `explanation`), not a string label. [reasoner.py:110](../reasoner.py#L110) does `direction = "backward" if intent == "root_cause" else "both"` — that comparison is always False, so the root-cause backward-BFS optimisation never fires. Predates v7.7.
- **Graph drift in shared SQLite.** Current state is **314 nodes / 457 edges** vs v7.6.6 BASELINE's **266 / 436** (+48 nodes, +21 edges). Every batch run used `--keep-graph` (no densify), so this is unexpected — likely the `reasoner.ask()` entry-resolution path is inserting nodes. Needs investigation before v7.7 quotes deltas "vs v7.6.6 baseline".
- **Question-file ground-truth conventions are inconsistent.** Mechanics and FPGA question files have zero inline `> expected_value:` blocks (their ground truth lives in `test_matrix_*.json`); linear_algebra has 6 `expected_value` fields that are string keywords, not numbers — handled now via keyword scoring. Worth a uniform convention before v7.7.
- **`SUP-XXX1`-style IDs fall through the parser.** Headers like `# --- SUP-VEC1: ... ---` don't match `\w+-Q\d+` (no literal `Q` before the digit), so they parse as bare `Q\d+`. ~12 fall-throughs across the math folders. Cosmetic; the question still runs.
- **Hard cap of 10 entry nodes on every query.** Visible uniformly across all 82 questions. Math/linear-algebra queries then fan out to ~70% of the graph regardless of question specificity; FPGA queries fan out to 20%–85% depending on topic. This asymmetry is exactly what v7.7's bridge-aware traversal needs to address — math queries currently can't narrow.

#### Files touched
NEW: `tools/analyze_evaluation.py`, `tools/finalize_evaluation.py`, `tools/rescore_evaluation.py`, `logs/v7.7_baseline/EVALUATION.md`, `logs/v7.7_baseline/raw/{mechanics,analytic_geometry,geometry_and_topology,complex_analysis,fpga,linear_algebra}.{json,log}`, `logs/v7.7_baseline/00_phase0_*.log`, `logs/v7.7_baseline/00_phase0_timing.txt`.
MODIFIED: `cli/query_runner.py`, `main.py`.

---

## [7.6.6] — 2026-05-08

### Mechanical sweep of 24 context_scope warnings → linter-clean baseline

v7.6.5 closed at 0 errors, 24 warnings — all uniform: cross-subdomain / cross-pillar bridges using `context_scope: Mathematics` where the linter (per `dataset.md`) expected the target's specific subdomain name. v7.6.6 sweeps them.

#### Changes
- **`tools/sweep_context_scope.py`** added (disposable). Builds a node_id → canonical-context map from the corpus directory tree; finds relations whose context_scope disagrees with the target's canonical context; surgically patches the offending lines via a regex anchored on `target_node_id`. Dry-run flag is non-negotiable.
- **24 `Mathematics` mismatches → canonical subdomain names** (Linear Algebra, Geometry And Topology, Analytic Geometry) across 20 atomic files: 5 in linear_algebra, 5 in analytic_geometry, 4 in complex_analysis, 2 in geometry_and_topology, 4 in classical_mechanics. The 5 mechanics→math edges are cross-pillar; the rest are cross-subdomain within math.
- **13 second-pass casing fixes** (`Geometry and Topology` → `Geometry And Topology`). The script's first canonicalisation kept "and" lowercase; the linter capitalises every word. After fixing the canonicalisation function and re-running with `--allow-any`, all 13 fell out.

#### Verification
- Linter post-sweep: **0 errors, 0 warnings, 135/135 files passing** ✓
- Relink: 218 s (3.6 min, atomic regen + 8 glossary cache hits, no LLM cost).
- Bridge tier distribution: **408 / 19 / 9** — unchanged from v7.6.5 ✓
- DB cross-subdomain context_scope values: `Geometry And Topology` (13), `Analytic Geometry` (4), `Linear Algebra` (2). DB cross-pillar values: `Linear Algebra` (5), `Classical Mechanics` (4). Zero `Mathematics` on bridges ✓
- Graph totals: 266 nodes / 436 edges, 13 si_unit — unchanged ✓
- Benchmarks NOT re-run (sprint-allowed skip; the change is metadata-only and v7.7 is the first sprint that consumes context_scope at traversal time).

#### Lesson
The sprint prompt's reference snippet for `directory_to_canonical_context` kept "and" lowercase; the linter source uses `" ".join(w.capitalize() for w in m.group(1).split("_"))` which capitalises every word. **The linter's canonicalisation is the canonical reference**, not the prompt's snippet. The script was corrected to match.

#### Files touched
NEW: `tools/sweep_context_scope.py`.
MODIFIED: 20 atomic files (16 in formal_sciences/01_mathematics/, 4 in classical_mechanics); `logs/v7.6.5/BASELINE.md` (v7.6.6 update section); `docs/CHANGELOG.md`, `docs/release notes.md`, `docs/ROADMAP.md`.

---

## [7.6.5] — 2026-05-08

### Corpus integrity finalization + clean v7.7 baseline

The parallel dataset cleanup that ran alongside v7.6.x engineering is closed. v7.6.5 captures the final audit, applies last-mile fixes, runs a fresh cold rebuild, and commits baseline benchmark numbers that v7.7 will be measured against.

#### Changes
- **`tools/corpus_audit.py`** added. Cross-corpus health report (dangling targets, body-length distribution, threshold breaches, spurious causality on similarity). Returns non-zero on blocker categories so it can gate sprint/release work.
- **`04.01.0202_estimation_bias_verification.md`** — three issues bundled: removed spurious `causality_type` from the `similar_to` relation; bumped 0.68 → 0.70 confidence on the same relation; replaced free-text `context_scope` (`ASIC Verification Planning`, `Organizational Failure Modes in CDC`) with canonical `Digital Logic` and `Cognitive Psychology`.
- **`04.01.0201_conway_law_team_fragmentation.md`** — replaced free-text `context_scope` (`ASIC Design Teams with Multiple Clock Domains`, `Multi-Team ASIC Design`) with canonical `Digital Logic` on both cross-pillar bridges.
- **Body-length spec** (Option B chosen). `dataset.md` "Prose Body Rules" updated from `180–250 words` to `180–300 words (hard ceiling 380)` across all four occurrences (concept template, RULE 8, two quoted templates). Rationale: mxbai-embed-large's 512-token hard limit accommodates ~380 words; the prior 250 was a conservative misread. The corpus has 17 files in the 344–365 range (mostly digital_logic explainers) that now sit within spec rather than being permanent exception cases.
- **`tools/corpus_audit.py` `body_too_long` threshold** raised 300 → 380 to match the new spec.

#### Verification
- Pre-flight audit: 127 atomic files, 127 node IDs, 278 relation refs, 0 dangling, 0 spurious causality, 0 below-threshold confidence (post-fix). All blocker categories empty.
- Cold rebuild: `recompile=1s, build=3511s, total=3512s` (~58 min). Logs in `logs/v7.6.5/`.
- Linter post-rebuild: 0 errors, 24 warnings, 135/135 files passing. (Down from 28 pre-cleanup. All 24 are uniform — cross-pillar / cross-subdomain bridges using `Mathematics` where the target's canonical subdomain is more specific. Style-only; v7.7 follow-up.)
- Bridge tier distribution: 408 same_subdomain / 19 cross_subdomain / 9 cross_pillar (compared to v7.6.4's 363/19/9; same_subdomain growth from the 12 new atomic files).
- `si_unit` populated on 13 nodes (mass, force family, momentum, timing intervals).
- Graph totals: 266 nodes, 436 edges.
- Benchmarks: FPGA 19/19 substantive ✓, Mechanics 5/5 ✓ (10 m/s², 16 N, 29.4 N, F=ma, ~15.24 N), BRG-Q1 49 N within 0.1 tolerance ✓.

#### Acceptance commentary
The "<10 linter warnings" aspirational target was not met (24 remaining). All 24 are the same category — bridges using `context_scope: Mathematics` instead of the more specific target subdomain — and are pure style, not data correctness. The other 13 acceptance criteria all hit. The 58-min rebuild is above the 30-min sprint estimate; root cause is the 12 newly-authored atomic files invalidating their artifacts plus the per-glossary LLM extraction cost. The deterministic glossary loader (queued for v7.7) is the targeted fix.

#### Out of scope (deferred)
- Migrating the 24 `Mathematics` → specific-subdomain context_scope warnings — small mechanical sweep; folds cleanly into v7.7.
- Trimming the 17 files in the 344–365 word range — under-spec now, no action needed.
- Auto-scoring benchmarks via `benchmark/run_benchmark.py` instead of substantive review.
- Pre-existing `> expected_value:` lines in geometry questions parsed as questions by `main.py --batch` — corpus annotation quirk, not v7.6.5.

#### Files touched
NEW: `tools/corpus_audit.py`, `logs/v7.6.5/BASELINE.md`, `logs/v7.6.5/00_timing.txt`, `logs/v7.6.5/01_recompile.log`, `logs/v7.6.5/02_build.log`, `logs/v7.6.5/03_linter.json`, `logs/v7.6.5/04_bench_fpga.log`, `logs/v7.6.5/05_bench_mechanics.log`, `logs/v7.6.5/06_bench_geometry.log`, `logs/v7.6.5/07_bench_summary.txt`.
MODIFIED: `docs/dataset.md`, `docs/CHANGELOG.md`, `docs/release notes.md`, `docs/ROADMAP.md`, `dataset_v7/04_social_sciences/01_cognitive_psychology/04.01.0201_conway_law_team_fragmentation.md`, `dataset_v7/04_social_sciences/01_cognitive_psychology/04.01.0202_estimation_bias_verification.md`.

---

## [Web UI v6.8] — 2026-05-07

### Dataset Cleanup tab + v7.6.x field surfacing

The dashboard sat at v6.7 since the FPGA-only era. The hardcoded domain filter couldn't filter the polymath corpus, the `bridge_tier` / `causality_type` / `si_unit` fields the v7.6.x sprints added were invisible in tooltips, and the user was reviewing v7.6.4's 28 linter warnings by reading raw stdout. v6.8 closes those gaps.

#### Changes
- **Dynamic domain filter** (`ui/system.py:get_distinct_domains`, `web_ui.py`): the multiselect is now populated from the actual loaded graph rather than a stale hardcoded list. The data load was moved before the sidebar so the domain set is available at render time.
- **Edge tooltip** surfaces `bridge_tier` (with the underscore-stripped human label) and `causality_type` (when present) alongside the existing relation/weight/citations/scope/reasoning fields.
- **Node tooltip** surfaces `si_unit` (with a code-formatted unit string) when the field is populated. Non-quantity nodes still render the prior tooltip.
- **Bridge-tier coloring toggle** (`Color Edges by Bridge Tier` sidebar toggle): when active, edges color via the new `BRIDGE_TIER_COLORS` palette — neutral grey for same-subdomain, cyan for cross-subdomain, rose for cross-pillar. The legend swaps to match.
- **`tools/yaml_linter.py --json` flag**: emits a structured `{findings: [...], summary: {...}}` JSON document instead of human-readable lines. Enables clean integration with the new Cleanup tab. Existing CLI usage unchanged when `--json` is omitted.
- **Dataset Cleanup tab** (`ui/cleanup_view.py`): third tab alongside Graph + Statistics. Runs the linter as a subprocess on first render and caches results in session state (Re-run linter button to refresh). Displays findings as filterable rows — by severity, by file substring, by message substring. Each finding has a Focus button that, when the file resolves to a node in the graph, sets `st.session_state.focus_target` so the graph view centers on that node. A Show path button reveals the full file path in a code block for manual copy.
- **Version label bumped** v6.7 → v6.8 in the sidebar caption.
- **Pre-existing `RELATION_COLORS` gap fixed**: added `implies` (was missing despite being one of the 15 valid relation types).

#### Verification
- `tools/yaml_linter.py --dataset dataset_v7 --json` → valid JSON, 28 warnings, summary 135/0/135 ✓
- `streamlit run web_ui.py` boots cleanly; `/` returns HTTP 200, `/_stcore/health` returns `ok`.
- All `ui/*` modules import cleanly.
- Helper sanity tests pass: `get_distinct_domains` deduplicates and sorts; `legend_html(color_by_tier=True)` swaps to tier palette; `_try_resolve_node` correctly maps atomic file paths to slug-form node IDs (4/4 cases including the no-resolution fallback).

#### Out of scope (deferred)
- Bridge health summary card in the Stats tab — v6.9 or v7.7 candidate.
- Confidence-threshold slider for edge filtering — sidebar is already busy.
- Linter finding → "apply fix" buttons — risk-prone, defer until standalone editor exists.
- Full 4-panel editor (Wikipedia + AI + text + graph) — different sprint.

---

## [7.6.4] — 2026-05-07

### Validation tightening: linter, Pydantic, JSON schema, corpus migration

The linter, JSON schema, and `dataset.md` had drifted out of agreement on `causality_type`. The linter advised authors to use `soft`, the JSON schema accepted `hard | soft | correlative`, `dataset.md` documented `hard | correlative` as canonical, and the Pydantic `RelationEdge` did not validate the field at all. The corpus accumulated 24 instances of `causality_type: soft` (across 19 files) following the linter's incorrect guidance. v7.6.4 brings all four sources into agreement and migrates the corpus.

#### Pre-investigation findings

- **Target-existence check works.** A synthetic atomic file with `target_node_id: "99.99.99.9999"` produced the expected `[FAIL] relation references unknown target_node_id=99.99.99.9999`. The Batch 3 dangling-target failures (`02.01.0035`, `02.04.00.0015`, `03.04.00.0020`, etc.) are caught by the linter today; the earlier "linter passed 123/123 after Batch 3 merge" claim must have been from before Batch 3 was committed.
- **Four-way disagreement** on `causality_type`: `dataset.md` (hard | correlative, optional), linter behavioral warning (soft | correlative), JSON schema (hard | soft | correlative, **required** on every relation), Pydantic (no validation). Sprint canonicalises on `dataset.md`.

#### Changes

- **`ir/schema.py`** — `RelationEdge.causality_type: Optional[Literal["hard", "correlative"]] = None`. Field is optional and validates strictly. Authoring `causality_type: soft` raises `ValidationError` at load time. Backwards-compatible deserialisation: existing artifacts without the field continue to load (default `None`).
- **`ingestion/atomic_md_loader.py`** — plumbs `rel_spec.get("causality_type")` through to `RelationEdge`. Previously the field was silently dropped at the loader layer.
- **`schemas/atomic_node.schema.json`** — removes `causality_type` from the relation `required` list (it's optional per `dataset.md`); narrows the enum from `[hard, soft, correlative]` to `[hard, correlative]`. The previously-required-but-actually-optional state was the source of 4 "missing causality_type" linter failures on files using `similar_to` (which legitimately omits the field); those failures are now resolved structurally.
- **`tools/yaml_linter.py`**:
  - New constant `VALID_CAUSALITY_TYPES = {"hard", "correlative"}` validates the field on every relation.
  - Behavioral warning text updated: `"expected 'correlative' or absent"` (was `"expected soft or correlative"`).
  - New cross-pillar / cross-subdomain bridge consistency check: warns when an edge's `context_scope` doesn't match the target's canonical subdomain context. Canonical names derived from the directory structure (`01_classical_mechanics` → `Classical Mechanics`), no hardcoded list.
  - New low-confidence warning: relations with `confidence < 0.70` warn unless the file's slug ends with `_unverified` (legitimate exception).
  - Helper `_id_subdomain_prefix` and `_bridge_tier_for_lint` mirror `pipeline.compile._compute_bridge_tier` for both 3-part (`02.01.0001`) and 4-part (`03.01.01.0101`) ID schemes.
- **Corpus migration** — `causality_type: soft` → `causality_type: correlative` across 19 files (24 instances). Mechanical `sed` rewrite; no body-text or other field changes. Coordinated with the user's parallel manual cleanup so no double-edits occurred.
- **`docs/dataset.md`** — RULE 7 + 7c rewritten; removed `soft` references; added the canonical-context rule and the `_unverified` exemption for low confidence. Confidence section updated with the 0.70 threshold and exception.

#### Acceptance verification

- Synthetic A: `target_node_id: 99.99.99.9999` triggers `[FAIL] unknown target_node_id` ✓
- Synthetic B: `causality_type: soft` triggers both `[FAIL] schema violation: 'soft' is not one of [hard, correlative]` and `[FAIL] not in VALID_CAUSALITY_TYPES` ✓
- Synthetic C: cross-pillar bridge `context_scope='Mathematics'` to a `02.01.*` target triggers `[WARN] target's canonical context is 'Classical Mechanics'` ✓
- Pydantic-level: `RelationEdge(causality_type='soft')` raises `ValidationError` ✓
- Pydantic-level: `RelationEdge(causality_type='correlative')` and `RelationEdge()` (omitted) both validate cleanly ✓
- Corpus migration: `grep -rl 'causality_type: soft' dataset_v7/` returns 0 ✓
- Linter post-migration: 132/3/135. The 3 remaining failures are the pre-existing Batch 3 forward-references (out of v7.6.4 scope per "Do not fix anything beyond these two checks"). 28 warnings — all newly-flagged style issues that the user is cleaning up in parallel batches.

#### Rebuild cost

The `ir/schema.py` change bumps `compilation_version`. The change is backwards-compatible (added optional field with default `None`); used the v7.6.3 manifest restamp trick to preserve cached glossary artifacts. Net cost: relink only (~30-60 sec, atomic recompile + glossary cache hits).

---

## [7.6.3] — 2026-05-07

### Bug-fix release: `bridge_tier` hierarchical-ID fix, `si_unit` moved to `BaseNode`

Two bugs surfaced by the v7.6.2 cold-rebuild verification (`logs/REBUILD_REPORT.md`). Both were small, orthogonal, and clearly diagnosed; v7.6.3 lands the fixes plus a relink (no LLM cost).

#### `bridge_tier` computation
- **Bug.** `_process_and_commit_batch` called `_compute_bridge_tier(str(rel.source), str(rel.target))` in the link phase, but `rel.source` and `rel.target` are slug IDs (`concept_betti_number`), not hierarchical IDs (`01.01.01.0301`). Splitting a slug on `.` yields a single-element list; two slugs always differ in their first element → every edge tagged `cross_pillar`. Confirmed: 360/360 edges in v7.6.2 had bad tier.
- **Fix.** `bridge_tier` is now computed at **relation construction time** inside `ingestion/atomic_md_loader.py`, where both source's `node_id` (frontmatter) and target's `target_node_id` (rel_spec) are still in scope as hierarchical strings. The buggy link-phase call in `pipeline/compile.py:_process_and_commit_batch` is deleted; the matching call in `resolve_vector_synonyms` is also removed (synonyms now use the SQL `same_subdomain` default).
- **Result after relink.** 363 `same_subdomain` (92.8%) + 19 `cross_subdomain` (4.9%) + 9 `cross_pillar` (2.3%). Cross-subdomain examples include `roots_of_unity → unit_circle` (01.01.04 → 01.01.01); cross-pillar examples include `sine_function → inclined_plane_analysis` (01.01.01 → 02.01).

#### `si_unit` placement
- **Bug.** v7.6.2 added `si_unit` only to `ConceptNode`. `negative_slack.md` is `node_type: failure` and declares `si_unit: "s"`; the field was silently dropped during ingestion. Result: 11/12 backfilled nodes carried units, the 12th did not.
- **Design call.** Re-authoring `negative_slack` as a concept would lose real semantic information — the failure classification drives arbitration laws (no-phoenix, etc.). The field belongs on the *quantity*, not the *node type*. v7.6.3 moves `si_unit: Optional[str] = None` from `ConceptNode` to `BaseNode`. All node types now carry it; the loader plumbs the field through for every node_type branch.
- **Result after relink.** 13 `si_unit` rows in SQLite. The 12 backfilled nodes plus `concept_linear_momentum: kg*m/s` (a node added between sessions whose authored frontmatter already contained `si_unit`).

#### Relink path (no LLM cost)
The fixes are deterministic, so a full LLM re-extraction is unnecessary. Procedure:
```
rm -rf data/knowledge_compiler.db data/qdrant_data
find data/compiled/dataset_v7/ -name '*.kir.json' -not -name '*glossary*' -delete
# (one-shot: update _manifest.json compilation_version stamps so backwards-compatible
#  schema bump doesn't invalidate cached glossary artifacts)
python main.py --path ./dataset_v7 --densify
```
Atomic files recompile in ~45s; glossary artifacts hit cache; total relink wall-clock ~1-2 min.

#### Verification
- Helper `_compute_bridge_tier` unit-checked across same/cross-subdomain/cross-pillar cases for both 3-part (`02.01.0001`) and 4-part (`03.01.01.0101`) ID schemes.
- `negative_slack` round-trips: `FailureNode` with `si_unit='s'`.
- Mechanics 5/5 PASS (post-fix, including MECH-Q5's unit-conversion catch yielding 15.24 N).
- FPGA 19/19 PASS (post-fix; see `logs/v7.6.3/bench_fpga.log`).
- Linter 125/135 PASS — the 10 failures are dangling `target_node_id` references in 12 atomic files added between sessions; pre-existing, not v7.6.3-induced.

---

## [7.6.2] — 2026-05-07

### Cache Hardening, Bridge Tier Tagging, Multi-Glossary Loader, `si_unit` Metadata

> Bundles the v7.6.1 cache + bridge_tier + multi-glossary work with the v7.6.2 `si_unit` schema addition into a single release, so the corpus pays only one cold rebuild.

#### Cache portability
- **`_kir_stem`** (`graph/compilation_cache.py`): both `source_path` and `dataset_path` are now resolved before `relative_to` is computed, so `.kir.json` artifact filenames encode the full relative path (`pillar__subdomain__file.md.kir.json`). Same-basename collisions are no longer possible — required as a precondition for the multi-glossary loader.
- **`_manifest_key`** (`graph/compilation_cache.py`): manifest dict keys are now resolved-relative path strings via a single helper. `get_artifact`, `load_artifact_with_meta`, `write_artifact`, `list_stale_artifacts`, and `prune_orphaned_artifacts` all route through it. Backwards-compatible read fallback rewrites legacy `str(source_path)` keys on next save; first conversion logs a one-line `INFO`.
- The manifest is now portable across cwds and across relative-vs-absolute `--path` invocations.

#### `--rebuild` deprecation, default invocation inversion
- **`main.py`**: the compilation cache is always active. `--rebuild` is a deprecated alias that emits `[DEPRECATED] --rebuild is now the default. Use --keep-graph to skip the SQLite/Qdrant wipe.` on stderr, then proceeds. Will be removed in v7.8.0.
- **New flag `--keep-graph`**: opts out of the SQLite/Qdrant wipe before linking, useful for fast incremental iteration when no source files were deleted. (Note: orphaned nodes from deleted source files are not yet cleaned up — `prune_orphaned_nodes` is a v7.7 task.)
- **Canonical first build is now**: `python main.py --path ./dataset_v7 --densify`.
- **Removed**: legacy SQLite-hash-skip path in `cli/ingestion.py:process_ingestion_queue`. The `compilation_cache is None` branch is now an explicit `ValueError`. Dead helpers `_build_text_tasks` and `_update_progress` deleted; unused `ThreadPoolExecutor`/`as_completed` imports removed.

#### Bridge tier tagging on every edge
- **`ir/schema.py`**: `RelationEdge.bridge_tier: Literal["same_subdomain", "cross_subdomain", "cross_pillar"] = "same_subdomain"`. Default ensures backwards-compatible deserialisation of v7.6 artifacts.
- **`pipeline/compile.py`**: new `_compute_bridge_tier(source_node_id, target_node_id)` helper. Computes the tier from dotted node_id prefixes during `_process_and_commit_batch` before SQLite upsert. Handles 3-part (`02.01.0001`) and 4-part (`03.01.01.0101`) ID schemes via the "everything except the trailing sequence component" subdomain rule.
- **`graph/sqlite_store.py`**: idempotent `ALTER TABLE edges ADD COLUMN bridge_tier TEXT DEFAULT 'same_subdomain'`. `insert_edge` writes the column. `get_decayed_subgraph` returns edges with `bridge_tier` populated for the v7.7 traversal layer.
- **`schemas/atomic_node.schema.json`**: `bridge_tier` added as optional enum on every relation. Authors don't normally set it manually; it's compile-time-computed.

#### Multi-glossary loader with scoped protection
- **`main.py`**: walks every `glossary.md` in `dataset_v7/`, computes a directory-derived dotted scope prefix (`01.01.02` for linear algebra, `02.01` for mechanics, `""` for the root fallback), sorts longest-prefix-first, and ingests each glossary as a separate `.kir.json` artifact. The path-encoded artifact filenames from the cache fix make this safe.
- **New helper `_glossary_scope_prefix`** derives the prefix from the directory's leading `NN_` digits.
- **New helper `find_protecting_glossary(node_id, glossaries)`** does longest-match lookup over a sorted list of (scope, entries) tuples; v7.7 traversal will consume it for scoped protection.
- **`process_ingestion_queue`** accepts a new `glossary_scope: str = ""` parameter; current behaviour logs the scope at ingestion time. Wiring for the v7.7 protection enforcement is now in place.

#### Root glossary cleanup (data migration)
- **`dataset_v7/glossary.md`**: trimmed from 53 entries to 3 genuinely cross-cutting entries (`Dimensional Analysis`, `Newton (N)`, `SI Units`). The remaining 50 entries duplicated terms that the per-subdomain glossaries now own; the most-specific glossary wins under the new scoping rule.
- **Subdomain glossary entries** updated to mention the parenthesised acronym for high-recognition terms: `Force (F)`, `Mass (m)`, `Acceleration (a)`, `Free Body Diagram (FBD)`, `Normal Force (N)`, `Block RAM (BRAM)`, `Clock Domain Crossing (CDC)`, `Clock Enable (CE)`, `Distributed RAM (LUTRAM)`, `Finite State Machine (FSM)`, `Phase-Locked Loop (PLL)`, `Single Event Upset (SEU)`, `Static Timing Analysis (STA)`, `Triple Modular Redundancy (TMR)`.
- **`03.01.01.0115_clock_enable.md`**: `CE` added to `aliases:` (was missing — the only acronym in the demotion set not already in atomic-file frontmatter).

#### `si_unit` metadata on concept nodes
- **`ir/schema.py`**: `ConceptNode.si_unit: Optional[str] = None`. SymPy-parseable string describing the SI unit of the physical quantity the concept represents. Absent for non-quantity concepts.
- **`schemas/atomic_node.schema.json`**: `si_unit` accepted as an optional nullable string field. No format validation at this layer (deferred to v7.10).
- **`graph/sqlite_store.py`**: idempotent `ALTER TABLE nodes ADD COLUMN si_unit TEXT` (matches the `bridge_tier` migration pattern). `upsert_nodes_batch` writes the column.
- **`ingestion/atomic_md_loader.py`**: `si_unit` plumbed from frontmatter into `ConceptNode` for atomic files.
- **Backfill** — 12 atomic concept nodes that represent physical quantities:
  - Mechanics (6): force=`N`, mass=`kg`, acceleration=`m/s**2`, kinetic friction=`N`, static friction=`N`, normal force=`N`.
  - Digital-logic timing (6): setup time, hold time, clock skew, negative slack, recovery time, removal time — all `s`.
- **Skipped** by design: Newton's Second Law (a law, not a quantity — represented as an equation node in v7.11), Free Body Diagram and Inclined Plane (analytical patterns), Unit Consistency (meta-concept), all mathematics nodes (mathematical objects, not physical), all non-timing digital-logic nodes (circuit patterns / failure modes / resources), all cognitive-psychology nodes.
- **Forward-references**: v7.10 (numeric guardrails) will add format normalisation and unit-mismatch detection in answers; v7.11 (equation nodes) will use `si_unit` for dimensional bookkeeping. v7.6.2 itself does no validation — it only stores the metadata.

#### One-shot artifact migration after upgrade
The `ir/schema.py` change bumps `compilation_version`, which invalidates non-deterministic artifacts:
```
python tools/cache_admin.py --recompile dataset_v7
python main.py --path ./dataset_v7 --densify
```

---

## [7.6.0] — 2026-05-07

### Added: Mathematics Corpus — Geometry, Linear Algebra, Analytic Geometry

#### New atomic nodes (43 files across 3 subdomains)
- **01_geometry_and_topology/** (14 nodes, `01.01.01.0301`–`01.01.01.0314`)
  Right triangle, Pythagorean theorem (+ application), hypotenuse, sine/cosine/tangent
  functions, angle/radians, unit circle, law of sines/cosines, triangle angle sum,
  Euclidean geometry, non-Euclidean geometry
- **02_linear_algebra/** (23 nodes, `01.01.02.0401`–`01.01.02.0423`)
  2D/3D vectors, vector addition, scalar multiplication, dot product, cross product,
  magnitude, unit vector, projection, basis vectors, linear independence,
  2×2 determinant, matrix definition/multiplication/inverse/transpose/identity/square,
  linear system, Gaussian elimination, row echelon form, Cramer's rule, solution set
- **03_analytic_geometry/** (6 nodes, `01.01.03.0316`–`01.01.03.0321`)
  Cartesian coordinate system, distance formula, midpoint formula, circle equation,
  triangle area, similar triangles

#### Domain schema scaffolding
- `dataset_v7/01_formal_sciences/01_mathematics/_schema/domain_schema.json`
- Per-subdomain `_schema/` files for geometry, linear algebra, analytic geometry

#### Relation fixes
- `01.01.02.0411_linear_independence`: `enables → used_in` for determinant relation
- `01.01.02.0412_determinant_2x2`: `similar_to` causality_type `hard → correlative`

#### Linter fix
- Added `context_scope: Mathematics` to all 43 new file relations (field required by schema)

#### Cross-pillar bridge edges
- `concept_sine_function` → `pattern_inclined_plane_analysis`
- `concept_cosine_function` → `pattern_inclined_plane_analysis`

#### Contradicts pairs added
- Euclidean Geometry ↔ Non-Euclidean Geometry
- Non-Euclidean Geometry ↔ Triangle Angle Sum

#### Benchmarks
- `baseline_geometry_v7.md`: 37/37 succeeded (BRG-Q1 numeric check: 49.0 N ✓)
- `baseline_linear_algebra_v7.md`: 44/44 succeeded
- `baseline_analytic_geometry_v7.md`: 18/18 succeeded
- FPGA regression: 19/19 ✓ — Mechanics regression: 5/5 ✓

---

## [7.5.0-migration] — 2026-05-06

### Migration: Pre-Geometry Corpus Restructuring (M.1–M.6)

#### M.1 — Directory restructuring
- dataset_v7/ reorganized into deep pillar/subdomain/specialty hierarchy
- `02_natural_sciences/01_classical_mechanics/` (10 mechanics nodes)
- `03_applied_sciences/01_computer_engineering/01_digital_logic/` (41 FPGA nodes)
- `04_social_sciences/01_cognitive_psychology/` (2 social science nodes)
- `_schema/` directories created at all levels

#### M.2 — Layer enum replacement (4 values → 7-level scientific hierarchy)
- Old: `physics`, `timing`, `architecture`, `rtl`
- New: `axiomatic`(0), `empirical`(1), `mechanistic`(2), `computational`(3), `systemic`(4), `behavioral`(5), `applied`(6)
- All 52 atomic files migrated; legacy coercion fallback kept in `ir/schema.py`

#### M.3 — Hierarchical node IDs
- Format: `{pillar_2d}[.{sub_2d}[.{sub2_2d}]].{seq_4d}` (e.g. `02.01.0001`, `03.01.01.0101`)
- `schemas/atomic_node.schema.json`: node_id and target_node_id changed to string with regex pattern
- `schemas/id_registry.json`: canonical ID → file path registry
- All 52 files renamed and all `target_node_id` cross-references updated

#### M.4 — Domain schema scaffolding
- 10 `_schema/domain_schema.json` files created (global + per-pillar + per-subdomain)
- Inheritance via `extends` field; child schema wins on conflict
- Newton's Second Law mediator check updated to hierarchical node IDs

#### M.5 — Ingestion skip rules
- No code change required: existing `_is_meta_path()` already skips `_`-prefixed dirs

#### M.6 — yaml_linter.py updates
- Validates hierarchical node_id format against `^\d{2}(\.\d{2}){0,2}\.\d{4}$`
- Validates pillar prefix of node_id matches directory path
- Validates layer against new 7-value enum
- Warns on behavioral layer node with `causality_type: hard`
- Checks `_schema/` directories exist for all second-level subdirectories


## [7.3.0] — 2026-05-06  Phase 3: FPGA Atomic Corpus & Relation-Type Validation

### Added

- **`dataset_fpga_atomic/`** — 42 hand-authored atomic Knowledge Compiler v7 nodes
  covering the full 15-question FPGA benchmark. Nodes 0001–0039 are applied-science
  FPGA/ASIC hardware concepts (pillar `03_applied_sciences`); nodes 0040–0041 are
  organizational bridge concepts (pillar `04_social_sciences`); node 0042 is a
  deliberately weak single-source claim for uncertainty testing.

- **Critical relations authored** for all benchmark questions:
  - Q1/Q2: `setup_time` and `hold_time` and `clock_domain_crossing` → `causes` → `metastability`
  - Q3: `two_ff_synchronizer` → `fixes` → `metastability`
  - Q4: `phase_locked_loop` → `decreases` → `clock_skew` → `increases` → `metastability`
  - Q5/Q6: `asynchronous_fifo` → `fixes` → `multi_bit_cdc_corruption`;
           `gray_code` → `enables` → `asynchronous_fifo`
  - Q7: `clock_gating` [asic_design] → `contradicts` → `clock_enable` [fpga_fabric] (flagship edge)
  - Q8/Q9: `ionizing_radiation` → `causes` → `single_event_upset` → `causes` → `soft_error`;
            `triple_modular_redundancy` → `prevents` → `soft_error`;
            `majority_voter` → `part_of` → `triple_modular_redundancy`
  - Q10/Q11: `isolation_cell` → `prevents` → `x_propagation`;
              `retention_register` → `enables` → `power_gating`
  - Q12: `clock_gating` → `causes` → `metastability` (CDC source context, STA-invisible)
  - Q13: `conway_law_team_fragmentation` and `estimation_bias_verification` →
          `increases` → `multi_bit_cdc_corruption` (cross-pillar soft edges)
  - Q14: node 0042 has tertiary source + confidence 0.55 on all relations
  - Q15: TMR has 4 sources (2 primary, 2 secondary) vs 2FF's 1 source (differentiated provenance)

- **`dataset_fpga_atomic/glossary.md`** — canonical definitions for all 42 concepts
  providing lexicon protection against conflicting extraction.

- **`dataset_fpga_atomic/_meta/`** — README, questions.md (15 benchmark questions),
  and test_matrix.json (copied from dataset_mini).

- **Relation type validation in `tools/yaml_linter.py`** — `VALID_RELATIONS` constant
  (15 allowed types) and lint check that rejects any relation type outside the allowed
  set. Prevents silent schema drift in future atomic file authoring.

### Validated

- All 42 atomic files + glossary pass `yaml_linter.py` with 43/43 PASS, 0 FAIL.
- FPGA benchmark (15 questions) run against atomic corpus; atomic answers match or
  exceed prose corpus quality on benchmark criteria.
- Mechanics benchmark unaffected: 5/5 pass, numeric 3/3 pass (no regression).

---

## [7.2.5] — 2026-05-05  Phase 2.5: Incremental Compilation via .kir.json Artifacts

### Added

- **`graph/compilation_cache.py`** — `CompilationCache` class: manifest I/O,
  staleness check, artifact read/write.  `compilation_version = SHA-256(domain_prompts.json
  || ir/schema.py)`.  Deterministic artifacts (atomic `.md`) immune to
  compilation_version changes.  Methods: `get_artifact`, `load_artifact_with_meta`,
  `write_artifact`, `list_stale_artifacts`, `prune_orphaned_artifacts`,
  `clean_dataset`, `compilation_stats`.

- **`IRBatch.to_json()`, `IRBatch.from_json()`, `IRBatch.merge()`** in
  `ir/schema.py` — JSON serialization round-trip and multi-batch concatenation
  for the compile cache.

- **`KnowledgeCompiler.link_artifact()`** in `pipeline/compile.py` — dispatches
  an artifact's IRBatch to `compile_atomic_batch` (with alias checking) for
  deterministic files or `_process_and_commit_batch` for prose/JSON files.

- **`_process_with_cache()` in `cli/ingestion.py`** — two-phase cache-aware
  ingestion.  Compile phase: for each stale/missing file, extract → write
  `.kir.json`.  Link phase: load all artifacts for the phase's paths → commit
  to SQLite + Qdrant.  Activated when `compilation_cache` is not None.

- **`--recompile` flag** in `main.py` — forces recompile of all artifacts before
  re-linking (use with `--rebuild`).

- **`--clean` flag** in `main.py` — deletes `data/compiled/{dataset}/` before
  recompile, triggering a full cold rebuild (use with `--rebuild`).

- **`--compilation-stats`** in `tools/cache_admin.py` — shows artifact count,
  size, and stale count per dataset.

- **`--recompile DATASET`** in `tools/cache_admin.py` — force-cleans compiled
  artifacts for a dataset, equivalent to `--rebuild --clean`.

- **Section 3.1 in `docs/development.md`** — documents the compile/link phase
  split, staleness rules, CLI flags, key classes, and performance profile.

### Changed

- `main.py` — `--rebuild` now uses the compilation cache: compile stale files
  only, then link all artifacts.  Prior full-recompile behavior is preserved
  via `--rebuild --recompile`.  `--rebuild --clean` also clears compiled
  artifacts before recompiling.

- `cli/ingestion.py` — `process_ingestion_queue` accepts two new optional
  parameters: `compilation_cache` and `force_recompile`.  Backward-compatible:
  when `compilation_cache=None` the old SQLite-hash incremental path runs.

### Acceptance criteria results
- A. Cold rebuild (`data/compiled/` deleted): 20 nodes, 29 edges — matches v7.2.0 baseline ✓
- B. Warm rebuild (all cached): **9 seconds** — well under 30 s target ✓
- C. Single-file change: only that file's `.kir.json` updated (mtime verified) ✓
- D. File deletion: artifact pruned, node/edge counts reflect removal ✓
- E. Prompt change: 1 prose artifact marked stale, 10 atomic unaffected ✓
- F. Benchmark identity: mechanics 5/5 OK, numeric 3/3 PASS ✓

---

## [7.2.0] — 2026-05-05  Phase 2: Atomic Ingestion Path

### Added

- **`ingestion/atomic_md_loader.py`** — `AtomicMarkdownLoader` class that loads
  YAML-frontmatter Markdown files directly into `IRBatch` without any LLM call.
  Validates against `schemas/atomic_node.schema.json` (via jsonschema) and
  `schemas/pillar_taxonomy.json`.  Derives deterministic string node IDs via
  `{node_type}_{slug(name)}`.  Resolves integer `target_node_id` fields to
  string IDs by lazily scanning the dataset directory.  Per-file failures logged
  to `data/ingest_failures.log`; batch continues for remaining files.

- **`FileLoader` Protocol in `cli/ingestion.py`** — Runtime-checkable protocol
  (`can_handle(path) -> bool` + `load(path) -> Optional[IRBatch]`).  Replaces
  ad-hoc extension checks with a loader registry returned by
  `_make_loader_registry(dataset_path)`.  Order: `AtomicMarkdownLoader`,
  `_JSONBatchLoader`, `_ProseMarkdownLoader`, `_PDFFileLoader`.  Tasks with
  `is_direct=True` call `compiler.compile_atomic_batch()`; prose/PDF tasks use
  the existing chunked LLM path.  Added `UnsupportedFileTypeError` sentinel.

- **`compile_atomic_batch()` in `pipeline/compile.py`** — Commits a pre-built
  `IRBatch` from an atomic Markdown file with source-type weighting.  Runs
  `Canonicalizer.check_alias_conflicts()` for each node before committing.

- **Source-type weighting in consensus formula** (`pipeline/compile.py`) —
  `_SOURCE_MULTIPLIERS = {primary: 1.0, secondary: 0.85, tertiary: 0.70}`.
  New weight: `min(1.0, confidence * multiplier + 0.05*(n−1))`.  Prose and
  JSON-batch paths default to `secondary`; atomic files carry their declared
  source type from frontmatter.

- **`check_alias_conflicts()` in `graph/canonicalizer.py`** — Scans all
  existing nodes for alias overlap with a new node.  Same-pillar match → caller
  merges deterministically.  Cross-pillar match → logs to
  `data/alias_conflicts.log` and emits a WARNING; nodes are left intact.

- **`physical_laws` array in `domain_schema.json`** — Mediator-path law
  definitions.  First entry: `newton_second_law` (Force → Acceleration must
  traverse Mass).

- **`check_physical_laws()` in `reasoning/law_enforcer.py`** — Post-traversal
  diagnostic: emits WARNING when a source→target pair declared in
  `physical_laws` has a direct edge in the subgraph but the required mediator
  node is absent.  Never blocks the answer.

- **`verify_store_sync()` in `pipeline/compile.py`** — Asserts SQLite node
  count equals Qdrant vector count after each build; logs ERROR on mismatch.

- **`_purge_orphaned_vectors()` in `main.py`** — Scrolls Qdrant after
  `merge_duplicate_nodes` and deletes any point whose payload `id` is no longer
  in SQLite, keeping stores in sync.

- **`dataset_mechanics_mini/`** — Hand-authored atomic corpus: 10 YAML-
  frontmatter Markdown nodes (Force, Mass, Acceleration, Newton's Second Law,
  Kinetic/Static Friction, Normal Force, Inclined Plane, Free Body Diagram,
  Unit Consistency Failure) plus `glossary.md`, `_meta/questions.md`,
  `_meta/test_matrix.json`, and `_meta/README.md`.

- **`must_compute` numeric validation in `benchmark/run_benchmark.py`** — Loads
  `_meta/test_matrix.json`; for questions with a `must_compute` block, applies
  `extraction_pattern` regex to the answer text and checks the extracted value
  against `expected_value ± tolerance`.  Summary table added to results
  Markdown.

- **`classical_mechanics` domain** — Added to `domain_schema.json`
  `tags.domains` and to `schemas/pillar_taxonomy.json`
  `02_natural_sciences.valid_domains`.

- **`pillar` field in `ir/schema.py` `BaseNode`** — Optional field added so
  atomic nodes carry their taxonomy pillar through ingestion into the graph
  store and alias-conflict detection.

### Fixed

- **`get_concept_context()` missing from `graph/sqlite_store.py`** — Referenced
  by `Canonicalizer.merge_nodes()` but never defined.  Added method that returns
  `{"node": data_dict, "type": node_type}` or `None`.

- **Orphaned Qdrant vectors after merge** — `merge_duplicate_nodes()` removed
  SQLite nodes without cleaning Qdrant, causing sync mismatch.  Fixed by
  calling `_purge_orphaned_vectors()` immediately after cleanup and moving
  `verify_store_sync()` to after the purge.

- **`pillar` not stored in node data JSON** — `AtomicMarkdownLoader` validated
  the `pillar` field but omitted it from `base_fields`, causing
  `check_alias_conflicts` to treat every atomic node as pillar-less and
  triggering spurious same-pillar merges.  Fixed by adding `pillar` to
  `base_fields`.

### Benchmark results

- `dataset_mechanics_mini`: 5/5 questions OK, 3/3 numeric checks PASS (Q1 10.0 m/s²,
  Q2 16.0 N, Q3 29.4 N).  Baselines saved to
  `benchmark/results/baseline_mechanics_v7alpha2.md`.
- `dataset_mini`: 19/19 questions OK, 0 failures.  Baselines saved to
  `benchmark/results/baseline_mini_v7alpha2.md`.

---

## [7.1.5] — 2026-05-05  Phase 1.5: LLM Response & Embedding Cache

### Added

- **`graph/llm_cache.py`** — SQLite-backed two-table cache (`response_cache`,
  `embedding_cache`).  Cache key for text calls is sha256 of canonicalized
  `{model, prompt, params, prompts_version}` where `prompts_version` is the
  sha256 of `domain_prompts.json` content — any prompt edit automatically
  invalidates all stale extraction entries.  Embedding vectors stored as
  float32 BLOB.  Methods: `lookup`, `store`, `record_hit`, `lookup_embedding`,
  `store_embedding`, `stats`, `invalidate_model`, `invalidate_older_than`,
  `clear`, `inspect`.

- **`CachedLLMClient` in `llm_client.py`** — Transparent wrapper around any
  `LLMClient` (Ollama or OpenAI).  On hit: returns cached response with no
  network call.  On miss: calls inner client, stores result.  Falls through to
  inner client on any cache error (corrupt DB, missing file).  `call_type`
  parameter tags calls by role (`extraction`, `synthesis`, `intent`) for
  per-type hit-rate stats.  `get_llm()` now respects `CACHE_ENABLED` env var
  (default `true`); `CACHE_ENABLED=false` returns the raw inner client,
  producing byte-identical output to v7.1.0-alpha.1.

- **Embedding cache in `vector/embeddings.py`** — `OllamaEmbeddingModel`
  checks SQLite before each `encode()` / `encode_batch()` call.  Batch path
  splits the list into cached (instant) and uncached (fetched) subsets, so
  partially-warm batches are still accelerated.  Controlled by the same
  `CACHE_ENABLED` env var.

- **`tools/cache_admin.py`** — CLI admin tool.  Subcommands: `--stats`,
  `--clear`, `--invalidate-model MODEL`, `--invalidate-older-than N`,
  `--inspect KEY`.  Reads from `data/llm_cache.db` by default (`--db` to
  override).

---

## [7.1.5.1] — 2026-05-05  Hotfix: questions.md Relocation & questions_v1 Cleanup

### Changed

- **`dataset_mini/questions.md` → `dataset_mini/_meta/questions.md`** — Moved
  the benchmark question file into the `_meta/` directory so it is excluded
  from ingestion by the `_is_meta_path()` guard introduced in Phase 1.  The
  old location at `dataset_mini/questions.md` was already excluded by the
  basename filter in `main.py`, but the move removes the second exclusion point
  and keeps all benchmark metadata co-located under `_meta/`.  All references
  updated: `benchmark/run_benchmark.py` (docstring), `dataset_mini/_meta/README.md`
  (table and run example).

### Removed

- **`benchmark/questions_v1.md`** — Deleted stale first-draft question file.
  Superseded by `dataset_mini/_meta/questions.md` and `dataset_mini/_meta/test_matrix.json`.

---

## [7.1.0-alpha.1] — 2026-05-05  Phase 1: Formula Fix, Schema Foundation, Linter

### Added

- **`_meta/` skip in ingestion** — `cli/ingestion.py` now exports `_is_meta_path(path)`
  which skips any file whose path contains a component starting with `_`  (covers
  `_meta/`, `_archive/`, `_drafts/`, etc.).  The filter is applied at the top of
  `process_ingestion_queue()` before hashing or queueing, eliminating ~20 garbage
  concept nodes that were generated from `README.md` and `test_matrix.json` in
  `dataset_mini/_meta/`.

- **Consensus formula v7 (Additive Bonus)** — Replaced the v6.8 Logarithmic-Scaled
  formula `min(1.0, confidence * (1 + 0.2 * log1p(n)/log1p(5)))` with:
  `weight = min(1.0, confidence + 0.05 * (n_sources - 1))`
  Changed in `pipeline/compile.py` and `graph/merge_util.py`.  Initial edge inserts
  now use `confidence` as weight (n=1 → 0 bonus) instead of defaulting to 1.0.
  This is the root cause fix for 100% of edges landing in the [0.9–1.0) bucket.
  Formula entry in `docs/architecture_glossary.md` updated with worked examples
  and archived previous formulas.

- **`schemas/` directory** — Three JSON Schema documents created at repo root:
  - `schemas/atomic_node.schema.json` — JSON Schema (draft-07) for v7 atomic YAML
    frontmatter.  Required fields: `node_id`, `name`, `node_type`, `pillar`, `layer`,
    `domain`, `functional_role`, `aliases`, `sources`, `schema_version`.
  - `schemas/pillar_taxonomy.json` — Defines five valid pillars (`01_formal_sciences`
    through `99_cross_cutting`) with their valid layers and domains.
  - `schemas/bridge_schema.json` — Rules for cross-pillar edges: verb whitelist,
    causality types, traversal thresholds, promotion eligibility, depth penalty.

- **`tools/yaml_linter.py`** — Standalone validation tool for the v7 atomic corpus.
  Accepts `--file PATH` or `--dataset DIR` with `--schema DIR` (default: `./schemas/`).
  Checks per file: YAML parseable, JSON Schema valid, pillar in taxonomy, pillar
  matches directory, exactly one H1 heading, relation `target_node_id` references
  exist in dataset.  Cross-file: alias collisions across pillars logged to
  `data/alias_conflicts.log`.  Per-file failures are isolated (run continues).
  Exit code 0 = all pass, 1 = any fail.

- **`dataset_v7/` directory tree** — Empty pillar directories scaffolded with
  `.gitkeep` and `_meta/README.md` documenting the atomic YAML format.

### Fixed

- **`merge_util.py` schema resilience (Task F)** — `merge_duplicate_nodes()` now
  uses `PRAGMA table_info(edges)` to discover columns dynamically instead of a
  hardcoded list.  The wipe-and-reinsert deduplication pass now preserves all
  columns automatically, preventing silent data loss when new columns are added
  in future phases (e.g. `is_bridge`, `causality_type`).

- **Initial edge weight bug** — Edges were being inserted with `weight=1.0` (the
  `insert_edge` default) instead of the LLM-emitted `confidence`.  Fixed in
  `pipeline/compile.py` by explicitly setting `rel_data["weight"] = rel.confidence`
  before the first insert.

### Benchmark

- `benchmark/results/baseline_mini_v7alpha1.md` — Post-formula-fix benchmark run
  against `dataset_mini`.
- `benchmark/results/diagnostic_mini_v7alpha1.json` — Post-formula-fix diagnostic.

### Migration notes

- **Must use `--rebuild`** after this release to get correct weights.  Existing
  databases have all weights at 1.0 due to the initial-insert bug.

---

## [7.0.0-alpha.0] — 2026-05-04  Phase 0: Observability Before Architecture

This release adds provenance tracking, a locked regression benchmark, and a
diagnostic harness to the working v6.8 system.  **No architectural changes are
made in this release.**  Phases 1–6 begin only after explicit instruction.

### Added

- **Benchmark lockdown** — `benchmark/questions_v1.md` is now the immutable
  answer-quality reference for all future phases.  Future question sets must use
  `questions_v2.md`, `questions_bridge_v1.md`, etc.  Do not edit `questions_v1.md`.

- **Benchmark runner** — `benchmark/run_benchmark.py` accepts `--dataset`,
  `--questions`, and `--output-dir` arguments.  For each question it captures a
  per-question trace (intent, entry nodes, traversed nodes/edges, response time)
  via the new `trace_callback` API, writes a timestamped Markdown results file,
  and appends one summary row to `benchmark/results/history.csv`.

- **Trace callback API** — `ReasoningEngine.ask()` now accepts an optional
  `trace_callback: Callable[[dict], None]` keyword argument.  When provided it
  is called once before returning with
  `{intent, entry_node_ids, traversed_node_ids, traversed_edge_ids, response_time_seconds}`.
  All existing callers are unaffected (default is `None`).

- **`dataset_name` provenance column** — Both the `nodes` and `edges` SQLite
  tables now carry a `dataset_name TEXT DEFAULT 'unknown'` column.  The column
  is added via a self-healing migration guard in `SQLiteGraphStore._initialize_db()`
  that runs every startup and is idempotent (no `OperationalError` on repeated runs).

- **Provenance stamping** — `KnowledgeCompiler` gains a `dataset_name` attribute
  (default `'unknown'`).  `cli/ingestion.py` sets it from
  `os.path.basename(os.path.normpath(path))` before each ingestion pass, so every
  node and edge written during that pass carries the correct dataset label.

- **`--diagnose` flag** — `python main.py --path <dataset> --diagnose` produces a
  calibration and structural health report:
  - (A) 10-bucket histogram of edge consensus weights (0.0–1.0)
  - (B) 10-bucket histogram of raw LLM-emitted confidence values (exposes
    whether the extractor emits calibrated uncertainty or always rounds up)
  - (C) Edge count by relation type, with `contradicts` count called out explicitly
  - (D) Isolated node count broken down by `node_type` (concept/pattern/failure)
  - (E) Top 10 nodes by aggregated citation count
  Output goes to stdout and to `data/diagnostic_report.json` for programmatic comparison.

### Changed

- `benchmark/results/baseline_v68.md` — first run of the benchmark wrapper
  against `./dataset_local` after `--rebuild --densify`.  This is the answer-quality
  reference point for all future phases.  Answers are semantically equivalent to
  the verified v6.8 output.

### Archived

- `dataset_eng/` has been zipped into `dataset_eng_archive.zip` at the repo root
  and removed from the active workspace.  The 16-domain engineering dataset is
  preserved in the archive but is not ingested in this or future phases unless
  explicitly re-enabled.

### Migration notes

- **First run after this release must use `--rebuild`** so the new `dataset_name`
  column is populated from scratch.  Rows ingested before this release will carry
  the migration default `'unknown'`.  A clean `--rebuild` against `./dataset_local`
  will populate `dataset_name = 'dataset_local'` on every row.

### Known v6.8 issues measured but not fixed in Phase 0

- **Weight calibration** — 100 % of edges fall into the High consensus band
  (≥ 0.80).  The bounded logarithmic formula does correct math; the root cause is
  that the LLM extractor rounds all confidence values to ≥ 0.80.  The `--diagnose`
  report exposes this in histograms A and B.
- **Isolated nodes** — ~39 nodes (e.g. `clock_signal`, `clock_period`, `bus`)
  have no surviving edges.  Reported in diagnostic section D.
- **`contradicts` regression** — edge count dropped from 8 to 4 between runs.
  Reported in diagnostic section C.

---

## [6.8.0] — 2026-05-04  Neuro-Symbolic Consensus Engine

- Logarithmic-Scaled Consensus formula replacing old Bayesian formula
- Split-model architecture: phi4:14b for fast intent analysis, deepseek-r1:14b
  for synthesis (saves ~4 min per 13-question batch)
- Vector-similarity synonym resolution (`--resolve-synonyms`)
- Structural repairs in Pydantic IR schema for cross-node hallucinations
- `dataset_local/` as primary active dataset

## [6.7.0] - 2026-04-28
### Added
- **Domain Conflict Detection:** Extraction prompts now include three few-shot examples covering basic physics, cross-domain contradictions (ASIC vs FPGA Clock Gating), and failure-fix patterns. The LLM is explicitly taught to emit `contradicts` edges when a concept is valid in one domain but an anti-pattern in another.
- **Structured Law Enforcement:** `domain_schema.json` now contains a machine-readable `structured_laws` array. Three laws are defined: `ontology_law_no_phoenix` (failure nodes cannot fix things), `functional_law_power_reset_isolation` (power-role nodes cannot fix reset-role failures), and `arbitration_law_fpga_supremacy` (ASIC curative edges are suppressed in FPGA-context queries when a `contradicts` edge exists).
- **DOMAIN CONFLICTS section in Evidence Matrix:** `_format_evidence_table` now emits a `⚠️ DOMAIN CONFLICTS DETECTED` Markdown table before causal evidence, so the synthesis LLM reads the conflict arbitration before forming its answer.
- **Split LLM Architecture:** `ReasoningEngine` now accepts a separate `analysis_llm_client` parameter. Intent classification and entity extraction use the fast `phi4:14b` model; final synthesis is reserved for `deepseek-r1:14b`. Saves approximately 4 minutes per 13-question batch by avoiding `<think>` token overhead on simple JSON tasks.
- **`contradicts` pass-through guarantee:** `_enforce_ontology_laws` never prunes `contradicts` edges — they carry arbitration signal and must always reach the synthesis prompt.
- **Entry node preservation:** `_enforce_ontology_laws` always preserves `entry_node_ids` in the surviving node set, preventing silent disappearance of query anchor nodes when all their edges are pruned by laws.
- **Seven synthesis arbitration rules:** `domain_prompts.json` synthesis instructions now include a CONFLICT PROTOCOL, explicit ARBITRATION HIERARCHY (FPGA Fabric > ASIC Design > Digital Logic), and AUTHORITY LANGUAGE directives (`DO NOT`/`MUST NOT` for weight ≥ 0.85).

### Changed
- **Bounded Bayesian consensus formula:** Replaced unbounded logarithmic accumulation `weight = confidence * (1 + ln(n_sources))` with `weight = min(1.0, 1 - (1 - confidence)^n_sources)`. Eliminates consensus weights > 1.0.
- **`_analyze_query` uses fast model:** Switched from `deepseek-r1` to `phi4:14b` for intent/entity extraction, removing 15–25 seconds of `<think>` token overhead per query.
- **Edge-ID deduplication in BFS:** `get_decayed_subgraph` now deduplicates traversed edges by `edge["id"]` instead of dict equality. The old approach included `decayed_weight` in the comparison, causing the same edge to be appended multiple times at different traversal depths.
- **Correct decay compounding in BFS:** Queue entries now pass `edge["weight"] * weight * decay_factor` instead of `edge["decayed_weight"] * decay_factor`, preventing double-application of decay.
- **`_node_type` injection in graph traversal:** `get_decayed_subgraph` now injects `node_data["_node_type"] = n_row["type"]` when loading each node, making the `type` column available for structured law evaluation in `_enforce_ontology_laws`.
- **Cached edge loading in scoring:** `_get_consensus_boosted_nodes` now calls `get_all_edges()` once and passes the result as `cached_edges` to all `_get_node_consensus_metrics` calls, eliminating N full table scans per query.
- **Top-k candidates increased to 10:** `scored_ids[:10]` (was `[:5]`) returns more candidate entry nodes for richer subgraph traversal.

### Fixed
- **Consensus weights > 1.0:** Logged values like `1.61` are eliminated by the bounded Bayesian formula.
- **False "topic not in graph" responses:** Entry node preservation ensures query anchors survive law enforcement pruning.
- **`_node_type` KeyError in law enforcement:** Structured laws referencing `src.get("_node_type")` no longer silently miss because the field was never populated.

---

## [6.6.0] - 2026-04-28
### Added
- **Batch node upserts:** `_process_and_commit_batch` in `pipeline/compile.py` now calls `upsert_nodes_batch` once per compilation batch instead of one HTTP call per node. Eliminates N×(Qdrant read + embed + write) overhead.
- **SQLite WAL mode:** `_initialize_db` now sets `PRAGMA journal_mode=WAL` and `PRAGMA synchronous=NORMAL` for concurrent read/write performance.
- **`upsert_nodes_batch` method:** Added to `SQLiteGraphStore` using `executemany` for bulk node insertion.
- **numpy-accelerated semantic chunker:** `ingestion/chunker.py` replaced pure-Python vector math with numpy vectorized ops for centroid rolling average and cosine similarity.
- **Layer-ranked BFS:** Graph traversal respects layer ranks from `domain_schema.json` to enforce physics-first causality.
- **Functional role filtering:** `_get_consensus_boosted_nodes` penalizes nodes from mismatched functional roles (e.g., `reset` nodes when querying `power` context).
- **Evidence Matrix provenance:** Every synthesis prompt includes a Markdown table with Source/Target nodes, Consensus Weight, Citation count, and Context Scope.

### Changed
- **`ReasoningEngine` constructor:** Added `analysis_llm_client` parameter to support split LLM architecture.
- **`domain_schema.json` hierarchy:** Layers defined as integer-ranked objects; `structured_laws` array added.
- **`domain_prompts.json` v6.7:** Added `causal_laws`, `probabilistic_scoring` tiers, `repair_guidelines`, and three few-shot extraction examples.

---

## [6.3.1] - 2026-04-28
### Fixed
- **Telemetry Crash:** Resolved `AttributeError: 'SQLiteGraphStore' object has no attribute 'get_file_hash'` by restoring file-tracking methods in `graph/sqlite_store.py`.
- **Pipeline Orchestration:** Restored full CLI argument support (`--workers`, `--ctx`) and multi-phase file routing (Glossary vs. Dataset) in `main.py` that were temporarily omitted during the v6.3 signature alignment.

## [6.3.0] - 2026-04-28
### Added
- **Source-Normalized Consensus:** `Densify` pass now uses a logarithmic weighting formula (`Confidence * (1.0 + ln(unique_sources))`) to mathematically protect edges that possess multi-document agreement from being pruned.
- **Deterministic Edge Hashing:** Replaced incremental edge IDs with MD5 hashes (`source_relation_target`) in `pipeline/compile.py` to elegantly merge duplicate LLM extractions and completely eliminate SQLite `UNIQUE constraint failed` crashes during large-batch runs.
- **Hybrid JSON Injection:** Proven support for dropping pre-compiled, human-verified JSON datasets directly into the pipeline to create indestructible, high-consensus anchor points (e.g., TMR and Soft Errors).

### Changed
- **Defensive Schema Validation:** Upgraded `ir/schema.py` to use Pydantic `BeforeValidator` and a custom `CoercedStr` alias. This automatically sanitizes LLM extraction hallucinations (like outputting a list of strings instead of a single string) without crashing the pipeline.
- **Consensus-Aware Reasoner:** The `ReasoningEngine` now extracts and formats `source_files` metadata, explicitly outputting "Citation Counts" and "High Consensus" flags in the context block provided to the reasoning LLM.
- **Database Schema Expansion:** Added the `source_files` column to the `edges` table in `graph/sqlite_store.py` to track the origin of every merged relationship.

## [6.2.0] - 2026-04-28
### Changed
- **Schema Unlock (Cross-Layer Physics):** Emptied the `rank_constraints` array in `domain_schema.json`. This correctly allows physical-layer events (e.g., Ionizing Radiation) to cause logic-layer events (e.g., Soft Errors) without being blocked by the Ontology Gatekeeper.
- **Prompt Synchronization:** Updated the `causal_laws` array in `domain_prompts.json` to explicitly allow "violations of properties" (like Setup and Hold times) to act as causal agents, aligning the LLM's extraction rules with the relaxed ontology schema.
- **Safe Negative Constraints:** Added specific negative constraints to `domain_schema.json` to prevent logical impossibilities, such as "a failure fixing another failure."

## [5.4.0] - 2026-04-28
### 🚀 Modular Domain Upgrade: Cross-Engineering Portability
*This release decouples the compiler logic from hardcoded hardware physics, allowing the engine to synthesize knowledge for any technical domain (e.g., Aerospace, Software, Finance) via external schema configuration.*

### Added
- **External Domain Schemas:** Implemented `domain_schema.json` to define "Laws of the Land" (Layers, Allowed Verbs, and Negative Constraints) outside of the Python source code.
- **Universal Node Parity:** Added `domain` and `sub_type` fields to all Pydantic models (`Concept`, `Pattern`, `Failure`) to ensure consistent provenance tracking and validation.
- **Natural Language Synthesis:** Restored the LLM's ability to provide detailed engineering advice by disabling forced JSON mode during the final reasoning stage (resolving the "Reasoning Paradox").
- **Enhanced Telemetry:** Restored `Ctx` percentage tracking in the CLI by updating `KnowledgeCompiler` return paths, allowing real-time context window profiling.

### Changed
- **Decoupled Architecture:** Removed hardcoded `KnowledgeLayer` and `RelationType` Enums. The system now utilizes dynamic string-based validation, resolving multiple `ImportError` blocks in the pipeline.
- **Relational-First Sync:** Hardened the commit sequence to persist data to SQLite *before* updating the Qdrant vector store, eliminating race conditions where concurrent workers failed to find metadata during semantic merging.
- **High-Performance Embedding Batching:** Upgraded the vector layer to utilize the modern Ollama `/api/embed` endpoint, enabling native GPU array processing and eliminating the sequential HTTP loop bottleneck.

### Fixed
- **The "Whitespace Trap":** Patched a critical `400 Bad Request` bug in the Ollama API by using a literal period `"."` to prevent the trimmer from sending empty strings to the embedding model.
- **Hardware-Safe Chunking:** Updated the `SemanticChunker` regex to safely handle decimals (e.g., `1.2 V.`) and Markdown newlines, preventing glossary terms from blowing out the LLM context window.
- **Pydantic/Dict Type Bridging:** Resolved "argument after ** must be a mapping" errors by implementing safe `model_dump()` checks for LLM-extracted batches.

---

## [5.1.0] - 2026-04-27
### 🚀 Major Release: The Enterprise Scale Neuro-Symbolic Engine
*This release transitions the system from a "smart vector RAG" prototype into a Physics-Aware, Probabilistic Knowledge Graph capable of resolving architectural contradictions and enforcing strict causal hierarchy.*

### Added
- **Layered Causal Hierarchy:** Introduced the `KnowledgeLayer` enum (`physics`, `timing`, `architecture`, `logic_rtl`, `tooling`) in `ir/schema.py`. Abstract artifacts (like Synthesis Latches) are now mathematically forbidden from "causing" fundamental physics (like Metastability).
- **Contextual Edge Scopes:** Relationships now support a `context_scope` field, allowing rules to be architecture-specific (e.g., Clock Gating is tagged as an anti-pattern for `[FPGA Fabric]` but an optimization for `[Mobile ASIC]`).
- **Intent-Aware Traversal (Directional BFS):** The `ReasoningEngine` now extracts user intent (`backward` for root causes, `forward` for effects) to restrict database traversal, preventing the engine from searching irrelevant downstream paths.
- **Precision Entry Points:** Replaced raw-query vector searches with LLM-driven Entity Extraction. The system now searches Qdrant using strict technical entities, curing the "CDC Bias" where broad questions always anchored to the most heavily connected nodes.
- **Cycle Detection & Weight Decay:** Added a `visited_nodes` set and hop-based decay multiplier (`0.85^depth`) to `SQLiteGraphStore.get_decayed_subgraph()`, capping traversal depth to 3 hops and eliminating infinite loops and 48-second timeout bugs.
- **Canonical Deduplication Engine:** Added `graph/canonicalizer.py` to handle Hard Deduplication. Fragmented entities (e.g., `cdc` and `clock_domain_crossing`) are now merged under a single `canonical_id`, gracefully unioning their aliases, descriptions, and significance weights.
- **Automated Graph Pruning:** Added `_prune_weak_edges` to the `--densify` compiler pass to sweep the SQLite database and delete isolated, zero-citation LLM hallucinations.
- **Enterprise UI Tracing:** The Streamlit `web_ui.py` now features a collapsible "System Auditing Trace" showing active causal pathways, traversal intent, and extracted core concepts.

### Changed
- **Reasoner Architecture:** The `ReasoningEngine` was refactored from a path-walking searcher into a high-level orchestrator. Graph-theory math and BFS traversal have been strictly delegated to the `SQLiteGraphStore`.
- **Ontology Validator:** Upgraded from a simple type-checker to a constraint-based physics engine featuring a `banned_causality` list (hard-coded protections against known LLM hallucinations like BRAM -> solves -> metastability).
- **Semantic Black Hole Protection:** Locked the `ConceptResolver` threshold to `>=0.90` to prevent aggressive over-merging during raw text ingestion.

### Fixed
- **Root Cause Misattribution:** Fixed a critical causal leak where "Clock Domain Crossing" (a system condition) was being treated as the fundamental physical cause of "Metastability", overshadowing Setup/Hold Time violations.
- **Sequential Pipeline Flattening:** Fixed an issue where sequential hardware pipelines (e.g., Mechanical Switch -> Debounce -> Synchronizer) were being stored as parallel alternatives.
- **AXI Handshake Misconception:** Corrected the graph logic to accurately reflect that the AXI handshake (`VALID`/`READY`) is a synchronous protocol that does *not* prevent metastability across asynchronous boundaries without dedicated clock converters.

---

## [4.9.0] - 2026-04-24
### Added
- **Interactive Provenance Overlays:** Added click-event listeners to the PyVis network graph in `web_ui.py`. Clicking a probabilistic edge now opens a UI matrix detailing Base Weight, Total Citations, and the Source Node Origins.

---

## [4.8.0] - 2026-04-23
### Added
- **Direct Ingestion Bypass:** Implemented a new pipeline feature allowing pre-extracted Cloud LLM JSON datasets (e.g., from ChatGPT, Claude, DeepSeek) to bypass the local chunking/extraction phases and inject directly into the SQLite compiler.
- **SQLite Damped Accumulation:** Introduced the mathematical formula for consensus weighting: `Weight = Weight + (Confidence * 0.2)` when multiple LLM sources agree on a specific causal edge.