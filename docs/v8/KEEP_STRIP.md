# v8 Phase 0 — KEEP / STRIP Inventory

**Date**: 2026-07-30. **Branch**: `v8-experiment`. **Status**: Phase 0 deliverable (no pipeline code touched).

**Classification semantics** (per the v8 charter):

- **KEEP** — earns its keep on existing evidence. Survives *regardless* of the Phase 2 outcome; present in both the v8-redesign and the v8-lite endgame.
- **STRIP** — decorative on existing evidence. Executed at Phase 3 unless Phase 2 produces a specific win that resurrects it. Items marked *(strip now)* are already-orphaned/dead and can be removed before Phase 2 without affecting the experiment.
- **UNKNOWN** — Phase 2 is precisely the test for this item. Verdicts made on the hand-curated atomic corpus do not transfer, because that corpus removed the ambiguity these features exist to handle. Classification deferred to Phase 2 evidence.

**Precedent**: the v7.12 intent-direction removal — diagnose first (Phase 0a/0b/0c), then remove with a measured zero-delta baseline. That is the template for every STRIP executed at Phase 3.

**Evidence base**: [logs/v7.13_validation/COMPARISON.md](../../logs/v7.13_validation/COMPARISON.md) (graph decorative on atomic corpus; benchmark underpowered), [logs/v7.14/REPORT.md](../../logs/v7.14/REPORT.md) (cross-pillar test: RAG 3/4, 0/4 bridges fired, entry-node selection is the binding constraint), [docs/case_study.md](../case_study.md) (development retrospective), [docs/feature_inventory.md](../feature_inventory.md) (v7.14-era per-feature assessment), [docs/performances.md](../performances.md), CHANGELOG v7.10–v7.13.

**Relationship to `feature_inventory.md`**: that document already assigned KEEP/CUT/MAYBE verdicts per feature and this inventory adopts most of them. It **diverges deliberately in one direction**: several inventory CUTs are re-classed here as UNKNOWN because they were judged on a corpus that had *no cross-source conflicts, no multi-source consensus, and no noisy extraction* — i.e. nothing for them to act on. COMPARISON.md itself flags this ("the corpus + benchmark … cannot speak to it"). Phase 2 exists to supply the missing regime; stripping those features before running it would make Phase 2 untestable. Divergences are marked **[≠inventory]** with rationale.

---

## 1. Authoring format & corpus

| Item | Verdict | Evidence / rationale |
|---|---|---|
| Atomic markdown + YAML frontmatter, one concept per file | **KEEP** | Foundation of everything downstream; eliminated whole classes of extraction errors (case study §5). Survives even in v8-lite. |
| Self-locating node IDs (`01.01.02.0444`) | **KEEP** | Makes audit/linting trivial; linter prefix check catches misplaced files. |
| `node_type` (concept/pattern/failure) | **KEEP** | Simple, load-bearing for schema validation. |
| `aliases` | **KEEP** | Required for entity/dedup matching (CDC ↔ Clock Domain Crossing). |
| `sources` with primary/secondary/tertiary | **KEEP** | Provenance + the authority-hierarchy input Phase 2's arbitration questions need. |
| `relations` array (target, relation, confidence, reasoning, context_scope) | **KEEP** | The graph-construction input. |
| `layer` — 7-layer scheme | **STRIP** (to 5-layer flat map) | Inventory: elaboration without observed benefit; original 5 layers sufficed. |
| `functional_role` field | **STRIP** *(strip now)* | Orphaned: the role-bias scoring it fed is itself strip-listed; never ablation-tested (inventory §1, §5). |
| `bridge_tier` field | **UNKNOWN** | Feeds bridge-tier traversal — see §6. **[≠inventory]** (inventory: CUT because "never fired"; v7.14 showed it never fired due to entry-node selection failure, a confound, not a verdict on tiers). |
| `si_unit` field | **KEEP** | Cheap; feeds unit_match scoring which caught real unit-confusion. |
| `causality_type` (hard/soft) | **UNKNOWN** (cheap to keep) | No observed impact yet; conflict corpora may use it; costs nothing. |
| Per-subdomain glossaries + scope-prefix loader | **KEEP** (mechanism), scale to corpus | Needed when ≥2 subdomains have colliding vocabulary — Phase 2's multi-source corpus is exactly that case. |

## 2. Ingestion pipeline

The original-vision (PDF/prose → LLM → graph) machinery lives here. **Phase 1/2 depend on this section — nothing in it may be stripped before Phase 2 runs.**

| Item | Verdict | Evidence / rationale |
|---|---|---|
| `KnowledgeCompiler` orchestration (compile → validate → upsert) | **KEEP** | Right shape; incremental artifacts. |
| `KnowledgeExtractor` (LLM → IRBatch → Pydantic validation + self-repair retry) | **KEEP** | The structured-extraction core; robust flow. Phase 1 benches *models through it*, not replacements for it. |
| `IRPrompts` / externalized prompt JSON | **KEEP** | Iteration without code changes. |
| `OntologyValidator` (extraction-time schema enforcement) | **KEEP** | Validate once, at extraction — produces a graph queries can trust. The keep-side twin of the strip-side query-time LawEnforcer (§7). |
| `ConceptResolver` (semantic dedup) + `Canonicalizer` | **KEEP** | Essential for messy LLM extraction — precisely the Phase 2 regime (`cdc` vs `clock_domain_crossing` fragmentation). |
| `SemanticChunker` (centroid-based, decimal-aware) | **KEEP** | Solves real PDF chunking problems; needed for Phase 2 noisy sources. |
| `PDFLoader` (Docling), `MarkdownLoader`, `AtomicMarkdownLoader`, `GlossaryLoader` | **KEEP** | The loader set covering both the original-vision path and the atomic path. |
| `compilation_cache` (file-hash incremental) + `llm_cache` | **KEEP** | Full rebuild ~58 min vs seconds incremental; measured. |
| Per-term glossary cache (v7.13) | **KEEP** | 5–10 min → 3–5 s per glossary edit; measured. |
| GPU residency pre-flight (`check_ollama_gpu_residency`) | **KEEP** (port to new runtime) | Caught the silent 5–10× CPU-offload slowdown. Must be generalized: it is Ollama-`/api/ps`-specific and the v8 runtime is LM Studio/OpenAI-compatible (see §13). |
| `densify_graph` | **UNKNOWN** | Inferred-edge densification was not load-bearing on atomics; on sparse noisy extractions it may matter. Phase 2 decides. |
| `_compute_bridge_tier` at link time | **UNKNOWN** | Follows `bridge_tier`'s fate (§6). **[≠inventory]** same confound rationale. |
| `merge_util` | **KEEP** | Manual repair tool for fragmented concepts; audits will need it in Phase 2. |

## 3. Storage

| Item | Verdict | Evidence / rationale |
|---|---|---|
| `SQLiteGraphStore` | **KEEP** | Right scale; WAL mode; no Neo4j over-engineering. |
| `QdrantVectorStore` | **KEEP** | Works, persistent; both modes run on it. |
| Ollama embedding batching + `mxbai-embed-large` | **KEEP** (runtime adapter needed) | Existing collections were embedded with mxbai; parity requires the same embedder (§13). |
| `get_decayed_subgraph` (BFS + decay, direction param) | **KEEP** | The traversal primitive; cheap; Phase 2's multi-hop questions run on it. |
| Citation-count tracking on edges | **KEEP** | Cheap infrastructure; feeds consensus (§below) whatever its fate. |
| Consensus formula bonus term (`n_sources`-dependent part) | **UNKNOWN** | Dead arithmetic on single-source atomics (n_sources≡1, DeepSeek audit). Phase 2's multi-source corpus is the first time it can be nonzero. **[≠inventory]** (inventory: CUT the 0.4/0.6 *entry-scoring* magic — agreed, §5 — but the edge-consensus concept itself is untested, not disproven). |
| `context_scope` on edges | **KEEP** | Carries the FPGA-vs-ASIC scoping that Phase 2 arbitration questions exercise. |
| Two Qdrant collections (graph payloads + raw atomic bodies) | **KEEP** | Required to run any graph-vs-RAG comparison; the ablation depends on it. |

## 4. Query orchestration

| Item | Verdict | Evidence / rationale |
|---|---|---|
| `ReasoningEngine.ask` 5-step pipeline | **KEEP** (target v5.4-size reimplementation at Phase 3) | Shape is right; v7 line count is elaboration (inventory: 100-line v5.4 reference vs 225+524 today). |
| Two-model split (fast analysis / deep synthesis) | **KEEP** | ~4 min saved per 13-question batch; measured. |
| `_analyze_query` entity extraction | **KEEP** for entity listing only | Its role as *entry-node selector* is replaced — see §5. |
| 4-way intent enum + direction routing | **removed in v7.12** | The precedent strip. Do not re-add (Phase 0c: `forward ⊂ both` for every query). |

## 5. Entry-node selection — the binding constraint

v7.14's central mechanism finding: phi4 term-extraction picked **zero** new-corpus atomics as entry nodes on 3 of 4 cross-pillar questions; all 4 expected bridges were unreachable from where BFS started. Any Phase 2 run that keeps this mechanism tests nothing but this known failure.

| Item | Verdict | Evidence / rationale |
|---|---|---|
| phi4 term-extraction as the *sole* entry-node source | **STRIP — replaced before Phase 2** (pre-registered, §12) | v7.14 tables: entry nodes missed every bridge source; descriptive phrasing ("near-threshold voltage", "Michaelis-Menten") never anchored. |
| Embedding-seeded entry nodes (query embedding → top-k node hits → seeds) | **ADD (Phase 2 precondition)** | Inventory §5's own recommendation ("hybrid"). Makes both modes share the retrieval front-end, so a Phase 2 graph win is attributable to traversal/arbitration — and a tie is definitive. |
| Vector search per extracted entity (Priority A) + global fallback (Priority B) | **KEEP** | Sound as *additional* seeding alongside embedding seeds. |
| Top-2/entity, max ~5 entry nodes (v5.4 sizing) | **KEEP** | v7's top-10 added complexity without demonstrated benefit. |
| Consensus-boost entry scoring (0.4·sim + 0.6·log1p(citations)) | **STRIP** | Untested magic numbers; inflates high-traffic nodes (the "Consensus Gravity" failure it was meant to fix). |
| `_apply_role_bias` (1.5×/0.1× role multipliers) | **STRIP** *(strip now)* | Magic numbers, never ablated; feeds off `functional_role` (stripped). |
| Cache-stability ordering (score desc, ID asc) | **KEEP** | Reproducibility; trivial. |

## 6. Traversal

| Item | Verdict | Evidence / rationale |
|---|---|---|
| BFS with `weight_decay` 0.85–0.90, `max_depth` 3–4 | **KEEP** | Core primitive, cheap, bounded. |
| Bidirectional union (v7.10 fix) | **KEEP** | Fixed a real dropped-edge regression (LIN-Q25). |
| Bridge-tier traversal + per-tier `TIER_DECAY` (0.95/0.80/0.65) | **UNKNOWN** | Never fired — but v7.14 proves the non-firing was caused upstream (entry selection). With embedding-seeded entries on a corpus whose bridge knowledge is *not* duplicated into hand-written prose, Phase 2 is the first fair test. **[≠inventory]** (confound + regime change: extracted corpora lack the prose duplication that made bridges redundant). |
| `gap_threshold=0.25` adaptive entry-count | **STRIP** | Part of the replaced entry mechanism (§5). |
| Cross-pillar bridge *edges as corpus content* | **KEEP** (the atomics), **UNKNOWN** (their graph-edge value) | v7.14: "the corpus is better for having them"; whether *edges* add value over embedded prose is exactly Phase 2's question. |

## 7. Query-time law enforcement (`reasoning/law_enforcer.py`, 231 lines)

| Item | Verdict | Evidence / rationale |
|---|---|---|
| `LawEnforcer.enforce` (query-time edge pruning) | **STRIP** | Duplicates extraction-time `OntologyValidator` at higher latency; no observed correctness delta (inventory §7). Validation belongs at extraction (§2). |
| Law-of-Layers + Domain Affinity Gate hardcoded rules | **STRIP** | Hardcoded for single audit anecdotes; untested; brittle. |
| `structured_laws` JSON evaluation — *mechanism* | **STRIP** | Hand-crafted per-failure rules, no ablation evidence. |
| `arbitration_law_fpga_supremacy` — *the arbitration behavior* | **UNKNOWN** | The one structured law that implements cross-source conflict arbitration — Phase 2's core question. If Phase 2 shows arbitration value, it re-lands as synthesis-prompt policy + corpus authority metadata, **not** as a query-time edge-pruning pass. **[≠inventory]**. |
| `check_physical_laws` mediator warnings | **STRIP** *(strip now)* | Warning-only; pure log noise; alters no output. |
| `contradicts` never pruned | **KEEP-AS-INVARIANT** | Wherever filtering happens, conflict edges must reach synthesis. Phase 2 depends on this invariant. |

## 8. Evidence formatting

| Item | Verdict | Evidence / rationale |
|---|---|---|
| Plain-text context block (v5.4 style) | **KEEP** | Sufficient; synthesis treats fancy tables the same as prose (inventory §8). |
| Markdown Evidence Matrix tables | **STRIP** | Formatting-only elaboration; no measured answer-quality gain. |
| Conflicts *section* (surfacing `contradicts` edges + arbitration instructions to synthesis) | **UNKNOWN** | The functional half of conflict presentation. First real workload arrives in Phase 2. **[≠inventory]** (inventory CUT the table formatting — agreed — but on a zero-conflict corpus the *function* was never exercised). |
| Entry-adjacent edge priority | **KEEP** | Cheap, correct relevance heuristic. |
| Evidence budget cap (~15 edges) | **KEEP** | Context discipline; unbounded evidence degrades synthesis. |

## 9. Synthesis & scoring

| Item | Verdict | Evidence / rationale |
|---|---|---|
| **Final Answer Block YAML contract (v7.8)** | **KEEP** | The single cleanest win of the project: 11/32 → 31/32 numeric by killing regex-extraction artifacts. First thing reimplemented in any rebuild. |
| Numeric extraction from the YAML block; keyword substring scoring; per-question `tolerance`; `unit_match` | **KEEP** | The deterministic scoring stack. (Known artifact: substring matching produced the VEC-Q15 `origin`/`original` false positive — Phase 2 keyword answers should use word-boundary matching; noted for the Phase 2 scorer, same scorer for both modes.) |
| Strict evidence-whitelist synthesis rule | **KEEP-MODIFIED** (Phase 2 design decision, pre-registered before runs) | Two documented refusal costs (VEC-Q21; v7.14 Q2) vs its anti-hallucination role in arbitration. Phase 2 form: answer from evidence; if evidence is insufficient, *say so, then answer from general knowledge explicitly flagged as such*. Applied identically in both modes' prompts. |
| SymPy unit algebra (Tier 1+2) | **KEEP** (Tier 3 stays deferred) | Feeds unit_match; cheap. |
| MECH-Q4-style cosmetic-block fix | **KEEP** (as the never-written 10-line post-processor) | Case study's lesson: three prompt-iteration attempts failed; the post-synthesis strip is the correct fix if it recurs. |

## 10. Schema

| Item | Verdict | Evidence / rationale |
|---|---|---|
| Schema cascade (pillar taxonomy, `extends` inheritance) | **KEEP** | Clean design, scaled through 3 new subdomains in v7.13 without friction. |
| `allowed_matrix` + `allowed_verbs` + `auto_corrections` + `negative_constraints` | **KEEP** | The extraction-time rule set that makes noisy extraction survivable; Phase 2 leans on it hard. |
| 7-layer nested `{rank, description}` | **STRIP** (flat 5-layer map) | See §1. |
| `tags.functional_roles` | **STRIP** *(strip now)* | Orphaned with role-bias. |
| `tags.domains` | **KEEP** | Cheap; useful for `context_scope` filtering in the arbitration corpus. |
| `structured_laws` array | **STRIP** (mechanism; arbitration behavior handled per §7) | Orphaned with LawEnforcer. |
| `physical_laws` array | **STRIP** *(strip now)* | Orphaned with `check_physical_laws`. |

## 11. Tooling, observability, docs

| Item | Verdict | Evidence / rationale |
|---|---|---|
| `yaml_linter`, `corpus_audit` | **KEEP** | 163/163, 0 dangling — the authoring safety net. |
| `baseline_rag_ablation.py` | **KEEP** | The discriminator. Runs on day one of any architecture change. |
| `side_by_side_review.py`, `analyze_evaluation.py`, `rescore_evaluation.py`, `finalize_evaluation.py`, `_score_helpers` + its tests | **KEEP** | The eval pipeline — the reason v7.13/v7.14 findings were possible. |
| `trace_callback` + report-JSON schema (entry_nodes, trace edges, latency) | **KEEP** | The reason v7.14's *mechanism* was diagnosable, not just its outcome. |
| Question-file format (`> expected_value:` etc.) | **KEEP** | Authoring-friendly; Phase 2 question sets use it. |
| `cache_admin`, `packager.py` | **KEEP** | Ops + audit-context tooling. |
| `web_ui.py` (Streamlit) + `ui/` views | **UNKNOWN** (freeze: keep as-is, zero investment) | Debug surface; not on the experiment's critical path. |
| `cloud_mapper.py`, `graph_reducer.py` | **STRIP** *(strip now)* | Unused in the entire v7 arc (inventory §11). |
| `benchmark/run_benchmark.py` | **KEEP** | Batch driver for the eval pipeline. |
| README "System Prompt Directive: do not suggest standard RAG" | **STRIP** *(strip now)* | The AI-direction lock-in artifact; the opposite of the v8 method. |
| README §8/§11 intent-machinery description | **STRIP** *(strip now — doc fix)* | Describes a feature removed in v7.12; known drift (case study §6). |
| `docs/ROADMAP.md`, `docs/knowledge_compiler_prd.md` | **STRIP** (mark historical) | Superseded by charter + this doc; keep in history, label as pre-v8. |
| `docs/case_study.md`, `COMPARISON.md`, `BASELINE.md`, `performances.md`, `CHANGELOG.md`, `dataset.md` | **KEEP** | The honest record. |

---

## 12. Pre-registered Phase 2 preconditions (the only graph-mode changes allowed before the decisive run)

Declared here, before any Phase 2 code, so wins/ties cannot be attributed to post-hoc tuning:

1. **Embedding-seeded entry nodes** (§5). Mechanical fix for the v7.14-diagnosed binding constraint. Both modes then share the same retrieval front-end; the ablated variable becomes *what happens after retrieval* (BFS + arbitration + structured evidence vs raw concatenation) — which is the actual architectural question.
2. **Softened evidence rule** (§9), identical wording in both modes' prompts.
3. **Word-boundary keyword scoring** (§9), same scorer both modes.
4. Everything else in graph mode runs **as currently shipped**. No new laws, no new weights, no bridge re-authoring, no prompt tuning beyond (2).

Kill bars for Phase 2 are pre-committed in the charter (graph ≥15% over RAG = justified; <5% = decorative, again) and restated in the Phase 2 design doc before any run; v7.13's COMPARISON.md is the reporting template.

## 13. Environment deltas the plan must absorb (2026-07-30 survey)

- **Ollama is gone** (no binary, no service, no `~/.ollama` store): phi4:14b / deepseek-r1:14b / mxbai-embed-large are no longer installed anywhere. `llm_client.py` (416 lines) is Ollama-native → the **OpenAI-compatible adapter is the one early Phase 1 code task** (charter-authorized), targeting LM Studio's server. The GPU-residency pre-flight (§2) must be ported off `/api/ps` at the same time.
- **LM Studio is installed** (`~/.lmstudio`, server active as recently as 2026-07-30) with models on the external NTFS drive `/run/media/leonardo/3EC63921C638DB3B/LLM/LMStudio/models/`. Present and Phase-1-relevant: `phi-4-Q4_K_M` (8.5 GB) + `phi-4-Q6_K` (12 GB) — the incumbent-extractor anchor; `Qwen3.6-27B-Q4_K_M` (16 GB); `Qwen3.6-35B-A3B-Q8_0` (35 GB MoE); `gemma-4-26B-A4B-it-Q8_0` (26 GB MoE, served 2026-07-29); `gpt-oss-20b-MXFP4` (12 GB); `Qwen3.5-9B-Q8_0` (8.9 GB). **Not on disk**: Phi-4 Reasoning Plus (any quant), deepseek-r1:14b, any embedding model — each needs a download decision.
- **Embedder parity**: `data/qdrant_data` + `data/qdrant_rag_baseline` were embedded with `mxbai-embed-large`. Reusing them requires the same embedder behind the new adapter; re-embedding from scratch is the alternative (cheap: 127–152 files).
- **Hardware**: RTX 3060 12 GB (GPU currently free), 60 GB RAM (~45 GB available), 5800X3D 8C/16T. **Three Hutter compression jobs (`eng_s4/s6/s8`) are pinning 3 threads at 100%** (~9.4 GB RSS total) — CPU-side MoE inference runs in parallel but will slow them; coordinate before long CPU sweeps, and check `~/Hutter/work/*/` monitors before taking the GPU.

## 14. Summary

| Verdict | Count (items) | Where they land |
|---|---|---|
| KEEP | ~45 | Both endgames: the atomic/authoring stack, extraction path, storage, eval + scoring + tracing, schema-cascade validation, synthesis contract. |
| STRIP | ~20 (of which 8 *strip now*) | v6.6 query-time enforcement layer, entry-scoring magic, formatting elaboration, orphaned fields/arrays, legacy tools, lock-in docs. Executed at Phase 3 with v7.12-style measured baselines. |
| UNKNOWN | 9 | Everything whose first real workload is the Phase 2 conflict corpus: conflict surfacing + arbitration behavior, consensus bonus, bridge tiers + link-time tagging, densification, `causality_type`, bridge-edge value, web UI (frozen). |

The v8-lite endgame (if Phase 2 ties) is the KEEP column and nothing else — which is, deliberately, the charter's list: atomic ingestion + linter + RAG + synthesis contract + eval tooling. The v8-redesign endgame (if the graph wins) is the KEEP column plus whichever UNKNOWN items the Phase 2 traces show actually carrying the win.
