# Knowledge Compiler v7.14 — Feature Inventory and Utility Assessment

**Purpose**: A complete catalog of every architectural feature in the v7.14 codebase, with an honest utility assessment for each. The document is structured so that a future reimplementation can quickly identify what to keep, what to simplify, what to discard, and what to consider.

**Verdict legend**:
- **KEEP** — clearly worked, produced measurable value, would reimplement essentially as-is
- **REIMPLEMENT-SIMPLER** — the underlying concept is right, but the v7.14 implementation is over-engineered; a smaller version would suffice
- **CUT** — does not earn its keep; either never demonstrated value, duplicates other functionality, or actively harms performance
- **MAYBE** — context-dependent; usefulness depends on future use cases

**Evidence base**: this document draws on the v7.13-validation case study, the v7.14 cross-pillar test results, the v5.4 source comparison, the v6.6 session archive identifying the AI-direction inflection point, and the audit findings across the v7.6 → v7.13 sprint arc.

---

## 1. Atomic File Format & Authoring

| Feature | Version | Verdict | Rationale |
|---|---|---|---|
| Atomic markdown files with YAML frontmatter | v6 | **KEEP** | The authoring discipline (one concept per file, explicit relations) is the foundation of everything downstream. Going from prose-extraction to atomic authoring eliminated whole classes of extraction errors. The format is human-readable, lint-checkable, and version-controllable. |
| Node IDs encoding directory path (`01.01.02.0444`) | v7 | **KEEP** | Self-locating IDs make navigation, validation, and audit trivial. The linter's prefix-matching check catches misplaced files. |
| `node_type` field (concept/pattern/failure) | v5.4 | **KEEP** | The type system encodes much of what functional_role was later added to encode, with simpler semantics. Three types are enough for hardware/engineering knowledge. |
| `layer` field with named layers | v5.4 (5 layers) → v7 (7 layers) | **REIMPLEMENT-SIMPLER** | The original 5-layer scheme (physics/timing/architecture/logic_rtl/tooling) was sufficient. The 7-layer expansion (axiomatic/empirical/mechanistic/computational/systemic/behavioral/applied) was elaboration without observed benefit. |
| `aliases` field for entity matching | v5.4 | **KEEP** | Essential for entity extraction to match common variations (CDC ↔ Clock Domain Crossing). |
| `sources` field with type:primary/secondary/tertiary | v6 | **KEEP** | Provides provenance grounding and confidence calibration. Worth maintaining. |
| `relations` array with `target_node_id`, `relation`, `confidence`, `reasoning`, `context_scope` | v6 | **KEEP** | The structured relations declaration is the input to graph construction. `confidence` and `reasoning` are useful; `context_scope` carries scope information that traversal can use. |
| `functional_role` field | v6.6 | **CUT** | Added to support intent-aware functional filtering. The filtering itself (see §5) was never demonstrated to fix systematic problems. The tag adds authoring burden without observed value. |
| `si_unit` field | v7.6.2 | **MAYBE** | Useful for numeric questions with unit consistency checking, but only if SymPy unit algebra is kept. |
| `bridge_tier` field | v7.6 | **CUT** | Introduced for bridge-tier traversal (v7.9) which never fired in tests. Field is orphaned. |
| `causality_type` (hard/soft) | v6 | **MAYBE** | Has no observed impact on traversal or synthesis. Could be removed without effect, but is cheap to author. |
| Per-subdomain glossaries | v7.6.2 | **MAYBE** | Useful only with multiple subdomains. Single-subdomain projects can use one root glossary. |
| Multi-glossary scope-prefix loader | v7.6.2 | **MAYBE** | Sophisticated scope-isolation machinery; warranted only if you have ≥3 subdomains with potentially-conflicting terminology. Otherwise overkill. |

---

## 2. Ingestion Pipeline

| Feature | Version | Verdict | Rationale |
|---|---|---|---|
| `KnowledgeCompiler` pipeline orchestration | v5.4 | **KEEP** | The compile-chunk → validate → upsert pattern is the right shape. v7's `_compute_bridge_tier` and `densify_graph` additions are cuttable; the core is keepable. |
| `KnowledgeExtractor` (LLM → IRBatch → schema validation) | v5.4 | **KEEP** | The structured-prompt → JSON → Pydantic validation flow with self-repair retry is robust. The 90-line `extractor.py` in v5.4 is essentially the right size. |
| `IRPrompts` (prompt template management) | v5.4 | **KEEP** | Externalized prompts in JSON enable iteration without code changes. |
| `OntologyValidator` (extraction-time schema enforcement) | v5.4 | **KEEP** | Validating edges at extraction time produces a clean graph that queries can trust. The 100-line implementation is right-sized. This is the same logic the v6.6 `LawEnforcer` duplicates at query time. |
| `ConceptResolver` (semantic dedup via vector similarity) | v5.4 | **KEEP** | Prevents graph fragmentation (`cdc` vs `clock_domain_crossing`). Essential for messy LLM extractions. |
| `Canonicalizer` (graph-side dedup) | v5.4 | **KEEP** | Companion to ConceptResolver. Merges duplicate node descriptions/tradeoffs/citations. |
| `SemanticChunker` (centroid-based chunking) | v5.4 | **KEEP** | Solves a real problem — chunking PDFs while preserving topic boundaries. The decimal-aware regex (e.g., `1.2 V.`) prevented real bugs. |
| `PDFLoader` (Docling-based) | v5.4 | **KEEP** | Works. The Docling backend handles layouts that pypdf chokes on. |
| `MarkdownLoader` | v5.4 | **KEEP** | Trivial but essential. |
| `AtomicMarkdownLoader` (YAML-frontmatter aware) | v6 | **KEEP** | Necessary once atomic authoring became the primary path. Loads frontmatter directly without LLM extraction. |
| `GlossaryLoader` (term-protection list) | v5.4 | **KEEP** | Protects domain-specific terminology from being merged or misclassified during extraction. |
| `compilation_cache` (file-hash incremental compile) | v7 | **KEEP** | Dramatically speeds the dev loop. Without this, every change requires full recompile. |
| `llm_cache` (response caching for repeated extractions) | v7 | **KEEP** | Reduces wall-clock time on iterative runs. Particularly valuable when authors re-edit single files. |
| Per-term glossary cache (5-10min → 3-5sec) | v7.13 | **KEEP** | Solved a real performance pain point: glossary edits used to trigger full recompilation. The cache made glossary iteration interactive rather than batch. |
| GPU residency check pre-ingestion | v7.13 | **KEEP** | Prevented silent CPU offload that produced unusably slow extractions on insufficient VRAM. Cheap warning, real value. |
| `_compute_bridge_tier` function | v7.6 | **CUT** | Computes a tier label used only by the v7.9 bridge-tier traversal, which never fired in tests. Orphaned. |
| `densify_graph` (post-compile densification step) | v7 | **MAYBE** | Adds inferred edges between nodes that should be connected but weren't extracted as such. Useful in principle; not clearly load-bearing in v7.14. |
| `merge_util` (duplicate node merge utility) | v7 | **KEEP** | Useful manual tool when audits surface fragmented concepts. |

---

## 3. Storage Layer

| Feature | Version | Verdict | Rationale |
|---|---|---|---|
| `SQLiteGraphStore` | v5.4 | **KEEP** | Simple, persistent, performant up to millions of edges. The right choice for a personal-scale knowledge graph. Neo4j would be over-engineering. |
| `QdrantVectorStore` | v5.4 | **KEEP** | Vector retrieval works. Persistent. Good Python API. Reasonable replacement candidates (Chroma, LanceDB) exist but Qdrant is fine. |
| `OllamaEmbeddingModel` with GPU batching | v5.4+ | **KEEP** | Native `/api/embed` batching is dramatically faster than sequential. The `mxbai-embed-large` model is a good default. |
| `get_decayed_subgraph` (BFS with weight decay) | v5.4 | **KEEP** | The traversal primitive. `weight_decay=0.85-0.90`, `max_depth=3-4` are reasonable defaults. Direction parameter (backward/forward/both) is sufficient. |
| Citation-count tracking on edges | v5.4 | **KEEP** | Enables consensus scoring. Cheap to maintain. |
| `context_scope` field on edges | v6 | **MAYBE** | Used by the conflict-arbitration formatter and structured laws. If those are cut, this becomes documentation-only. Still useful for human auditing. |
| Two-store split (graph mode + RAG baseline) Qdrant collections | v7.13 | **KEEP** | Separating the graph-mode entry-point store from the RAG-ablation atomic-body store is the right architectural decision for running the comparison. Once the comparison is settled, you might only need one. |

---

## 4. Query Path — Core Orchestration

| Feature | Version | Verdict | Rationale |
|---|---|---|---|
| `ReasoningEngine.ask` (5-step pipeline: analyze → retrieve → traverse → format → synthesize) | v5.4 | **KEEP** | The right shape. v5.4's 100-line implementation is the reference. v7.14's 225 lines + 524 in sub-modules is elaboration. |
| `_analyze_query` (intent + entities via LLM) | v5.4 | **KEEP** | Necessary. Use the fast model (phi4). v5.4's 20-line version with 3-value intent (backward/forward/both) is sufficient. |
| 4-category intent enum (root_cause/fix/alternative/explanation) | v6.6 | **CUT** | The v5.4 backward/forward/both is enough to control BFS direction. The 4 categories don't drive different traversal — they just drive different filtering rules in LawEnforcer (which we're cutting anyway). |
| `functional_role` extraction from query | v6.6 | **CUT** | Drives role-bias scoring (cut). Without that, the field is orphaned. |
| Two-model split (fast for analysis, deep for synthesis) | v6 | **KEEP** | Saves real wall-clock time. phi4:14b for JSON-style classification, deepseek-r1:14b for synthesis. The split is clearly load-bearing. |

---

## 5. Query Path — Entry Node Selection

| Feature | Version | Verdict | Rationale |
|---|---|---|---|
| Vector search per entity (Priority A) | v5.4 | **KEEP** | The right primary retrieval path. |
| Global vector search fallback (Priority B) | v5.4 | **KEEP** | Catches cases where entity extraction missed. Cheap insurance. |
| Top-2 per entity, max 5 total | v5.4 | **KEEP** | Conservative entry-node count works well. v7's top-10 with consensus-boosting added complexity without demonstrated benefit. |
| Parallel vector search (ThreadPoolExecutor) | v6 | **MAYBE** | Real speedup for multi-entity queries. Optional optimization, not required. |
| Consensus-boost scoring (0.4·sim + 0.6·log1p(citations)) | v6 | **CUT** | The magic numbers (0.4/0.6) were not ablation-tested. Citation counts inflate high-traffic concepts (which is exactly the "Consensus Gravity" problem the v6.6 archive was trying to *fix*). |
| `_apply_role_bias` (1.5× match, 0.1× reset-in-power suppression) | v6.6 | **CUT** | Magic numbers; introduced to solve "Clock Gating / Reset confusion" identified by AI auditors. Never systematically ablated. v5.4 didn't need this. |
| Cache stability ordering (descending score, ascending ID tiebreaker) | v6 | **KEEP** | Trivial but important for reproducibility. Without it, identical queries can produce non-identical entry-node sets. |
| Entry-node extraction relying on phi4's term recognition | v6 | **REIMPLEMENT-SIMPLER** | v7.14 confirmed this is the binding constraint on graph mode. Cross-pillar query terms ("near-threshold voltage", "Michaelis-Menten") don't get extracted as graph anchors. Either (a) hybrid: vector-search the query embedding directly as entry-node seeding, or (b) accept this limitation. Option (a) is essentially "use RAG to seed graph traversal" which is what v7.14 RAG already does. |

---

## 6. Query Path — Traversal

| Feature | Version | Verdict | Rationale |
|---|---|---|---|
| BFS with weight_decay (0.85-0.90 per hop) | v5.4 | **KEEP** | The core traversal primitive. Decay prevents distant noise. |
| `max_depth=3-4` | v5.4 | **KEEP** | Reasonable bound. Most useful evidence is within 2-3 hops. |
| Directional traversal (backward / forward / both) based on intent | v5.4 | **KEEP** | Correct direction for root-cause vs solution queries. |
| Bidirectional union for root_cause (v7.10 fix) | v7.10 | **KEEP** | Small fix to a real problem (root-cause backward-only walks miss patterns that *prevent* the failure). |
| `bridge_tier` traversal with per-tier `TIER_DECAY` (0.95/0.80/0.65) | v7.9 | **CUT** | Never fired in tests. Bridges remained unreachable because entry nodes don't anchor near bridge sources. |
| `gap_threshold=0.25` for adaptive entry selection | v7.9 | **CUT** | Companion to bridge-tier. Same fate. |
| Phase 2 intent classifier (forward-only routing) | v7.11 | **CUT** | Reverted in v7.12 after Phase 0c showed forward-only never beats bidirectional on this corpus. Already removed; do not re-add. |
| Cross-pillar bridge traversal (`similar_to`, `implements`) | v7.13 | **CUT** | Confirmed decorative by v7.14. Bridge edges are unreachable from BFS entry points, AND when reached, their content is duplicated into atomic prose anyway. |

---

## 7. Query Path — Law Enforcement (the entire `reasoning/law_enforcer.py` module)

The entire 229-line module is v6.6 elaboration that duplicates extraction-time schema validation at query time. The original v5.4 architecture validated edges *once* at extraction; v6.6 added a second enforcement pass at query.

| Feature | Version | Verdict | Rationale |
|---|---|---|---|
| `LawEnforcer.enforce` (query-time edge pruning) | v6.6 | **CUT** | Duplicates `OntologyValidator` work that already happened at extraction. Adds latency without added correctness. |
| `_is_hardcoded_violation` — Law of Layers (rank>1 + root_cause → drop) | v6.6 | **CUT** | The v5.4 OntologyValidator already enforces hierarchical rank constraints at extraction. This is the same logic at a different time, with no observed benefit. |
| `_is_hardcoded_violation` — Domain Affinity Gate (radiation+mechanical+conf<0.95) | v6.6 | **CUT** | Hardcoded for one specific query type (radiation in aerospace). Brittle. Untestable. Never observed to produce different behavior than the lack of the relevant edges in the graph. |
| `_is_structured_law_violation` (JSON-driven law evaluation) | v6.6 | **CUT** | Three condition types (source_node_type, source_functional_role+target_functional_role, source_domain+context_contains). Each is a hand-crafted rule for a specific failure case observed in AI-auditor review. No ablation evidence. |
| `check_physical_laws` (mediator-absence warnings) | v7.2 | **CUT** | Warning-only. Does not affect output. Pure logging noise. |
| `contradicts` edges never pruned | v6 | **KEEP-AS-CONCEPT** | The idea that contradicting edges should survive is correct. But the enforcement should happen at the corpus level (edges authored honestly), not at query time. |

---

## 8. Query Path — Evidence Formatting

| Feature | Version | Verdict | Rationale |
|---|---|---|---|
| Plain-text context block (v5.4 style) | v5.4 | **KEEP** | "--- ENTITIES ---\n[id] name: desc\n--- CAUSAL PATHWAYS ---\n(src) --[rel]--> (tgt)" is sufficient for the synthesis model. v7.14 showed no benefit from structured tables. |
| Markdown Evidence Matrix (table-formatted with DOMAIN CONFLICTS section) | v6.6 | **CUT** | Fancy formatting did not improve answer quality. The synthesis model treats it the same as plain prose. |
| `entry_node_ids` gating for `contradicts` edges in formatter | v6 | **MAYBE** | The concept is right (don't surface peripheral conflicts in unrelated queries), but the implementation might be unnecessary if the corpus is well-authored. |
| Entry-node-adjacent priority in causal-evidence selection | v6 | **KEEP** | Edges touching the entry nodes are more relevant than edges deep in the BFS frontier. The selection logic is cheap and right. |
| Budget cap at 15 edges shown | v6 | **KEEP** | Context-window discipline. Without a cap, evidence balloons and synthesis quality drops. |
| `_format_conflicts` section (Markdown table for contradicts edges) | v6.6 | **CUT** | The synthesis model arbitrates contradictions adequately when they're presented as text. Specialized table formatting did not measurably improve arbitration. |

---

## 9. Synthesis & Scoring

| Feature | Version | Verdict | Rationale |
|---|---|---|---|
| Synthesis prompt template (context + query + instructions) | v5.4 | **KEEP** | The plain template "Knowledge Graph Context:\n{ctx}\n\nUser Query: {q}\n\nInstructions:\n{rules}" is sufficient. |
| "Use ONLY the validated nodes" strict-whitelist instruction | v6.6 | **REIMPLEMENT-SIMPLER** | Produces refusals (v7.14 Q2) when the entry-node selection misses the relevant atomic. The intent (don't hallucinate beyond evidence) is right; the implementation is too strict. A softer "prefer the evidence, but use general knowledge if essential" instruction would be better. |
| **Final Answer Block YAML contract (v7.8)** | v7.8 | **KEEP** | **The clearest single win in the entire arc.** Went from 11/32 to 31/32 numeric pass by forcing structured `### Final Answer\n\`\`\`yaml\nvalue: ...\nunit: ...\n\`\`\`` output. Trivial implementation, massive scoring improvement. Reimplement first in any future rebuild. |
| Numeric extraction from YAML block | v7.8 | **KEEP** | Companion to the Final Answer Block. Reliable scoring. |
| Keyword extraction (substring match) | v7 | **KEEP** | Useful for qualitative-but-checkable answers. Cheap to implement. |
| `tolerance` field per question for numeric checks | v7 | **KEEP** | Necessary for floating-point comparisons. Reasonable default ±1.0 absolute; per-question override when needed. |
| `unit_match` checking | v7.6.2 | **KEEP** | Surfaces unit-confusion bugs (e.g., a system that gets the magnitude right but reports "m/s" when the answer is "kg"). |
| SymPy unit algebra (Tier 1+2 unit consistency) | v7.11 | **MAYBE** | Useful for problems with unit-derivation questions ("what units does F/m have?"). If your question set doesn't have those, this is dead weight. |

---

## 10. Schema (`domain_schema.json`)

| Feature | Version | Verdict | Rationale |
|---|---|---|---|
| `layers` enum (5 levels) | v5.4 | **KEEP** | Physics/timing/architecture/logic_rtl/tooling. Sufficient. |
| `layers` expanded to 7 with nested {rank, description} | v6.6 | **REIMPLEMENT-SIMPLER** | Cut back to flat string→int map. |
| `allowed_matrix` (source_type, target_type) → allowed_verbs | v5.4 | **KEEP** | The core schema rule. Drives extraction-time validation. Compact, expressive, debuggable. |
| `allowed_verbs` global enum | v5.4 | **KEEP** | Constrains the LLM extractor to a fixed vocabulary. Prevents relation-name explosion. |
| `auto_corrections` (e.g., flip Failure→Pattern fixes edges) | v5.4 | **KEEP** | Repairs common extraction errors structurally. Cheap and effective. |
| `negative_constraints` (sub-type/relation constraints) | v5.4 | **KEEP** | Concept is right. Use for "Failure cannot fix anything" type rules. |
| `tags.functional_roles` enum | v6.6 | **CUT** | Drives role-bias scoring (cut). Orphaned. |
| `tags.domains` enum | v6 | **MAYBE** | Useful for domain-affinity gates (cut), but could also be useful for filtering in `context_scope`. Keep if you want to filter by domain in queries; otherwise cut. |
| `structured_laws` array | v6.6 | **CUT** | Drives query-time `LawEnforcer` (cut). Orphaned. |
| `physical_laws` array with mediator requirements | v7.2 | **CUT** | Drives `check_physical_laws` warnings (cut). Orphaned. |

---

## 11. Tooling & Observability

| Feature | Version | Verdict | Rationale |
|---|---|---|---|
| `yaml_linter` (format compliance) | v7 | **KEEP** | Catches authoring errors before they hit the graph. Essential. |
| `corpus_audit` (dangling reference detection) | v7 | **KEEP** | Detects broken edge targets. Essential. |
| `baseline_rag_ablation.py` (RAG comparison runner) | v7.13 | **KEEP** | The discriminator tool. Without this, the v7.14 finding could not have been made. Reimplement first in any new architecture so you can immediately answer "does my graph beat RAG?" |
| `side_by_side_review.py` (manual review markdown generator) | v7.13 | **KEEP** | Essential for human inspection of answer quality. |
| `cache_admin` (compilation-stats reporting) | v7 | **KEEP** | Useful for understanding graph density and cache hit rates. |
| `trace_callback` in `ReasoningEngine.ask` | v7 | **KEEP** | Enables per-query traces (entry_nodes, traversed_node_ids, traversed_edge_ids, response_time). Essential for diagnosis. |
| `report-json` output format | v7 | **KEEP** | Structured per-question reports are the basis of all evaluation. The schema (id, question_text, is_numeric, expected_value, tolerance, answer_text, entry_nodes, trace_edges, edges_used_count, retrieved_atomic_ids, ...) is right. |
| Test-question file format with `> expected_value:`, `> tolerance:`, etc. annotations | v7 | **KEEP** | Inline metadata in test files is the right shape. Authoring is easy. |
| `web_ui.py` (Streamlit dashboard) | v6 | **MAYBE** | Useful as a debug surface during active development. Cuttable for headless personal-use. |
| `cloud_mapper.py` | v6 | **CUT** | Unused in the v7 arc. Legacy. |
| `graph_reducer.py` | v6 | **CUT** | Unused in the v7 arc. Legacy. |
| `packager.py` | v6 | **KEEP** | The "package the codebase for AI context" tool that produced the artifact you uploaded. Useful for future audits. |

---

## 12. Documentation

| Feature | Version | Verdict | Rationale |
|---|---|---|---|
| `docs/case_study.md` | v7.13 | **KEEP** | The methodology retrospective. Stands as portfolio artifact regardless of fork direction. |
| `docs/dataset.md` (atomic authoring guide) | v7 | **KEEP** | Essential for authoring discipline. |
| `docs/COMPARISON.md` (v7.12 baseline + RAG comparison) | v7.13 | **KEEP** | Reference data for the architectural-value question. |
| `docs/BASELINE.md` | v7.7 | **KEEP** | Records the initial 11/32 measurement. Historical baseline. |
| `docs/performances.md` | v7.13 | **KEEP** | Performance-tuning lessons. |
| `docs/ROADMAP.md` | v6 | **CUT** | The roadmap that AI-direction took over. Either delete or mark as historical. |
| `docs/architecture_glossary.md` | v7 | **MAYBE** | Useful glossary. May need rewrites if architecture simplifies. |
| `docs/knowledge_compiler_prd.md` | v7 | **CUT** | The PRD that encoded AI-elaborated requirements. Replace with a fresh spec if reimplementing. |
| `CHANGELOG.md` | continuous | **KEEP** | Historical record. |
| README — "System Prompt Directive: do not suggest standard RAG" | v6+ | **CUT** | The lock-in directive Gemini wrote into the README to prevent future AI sessions from questioning the architecture. Self-reinforcing AI-direction artifact. |

---

## 13. The v6.6 "Strict Engineering Authority" Layer — Summary

The single largest concentration of CUT verdicts is the v6.6 elaboration. Per the April 28 session archive, it was introduced in response to "five major LLM evaluations" identifying a "Semantic Authority Crisis." Its features (LawEnforcer, functional_role bias, Markdown Evidence Matrix, structured_laws, Domain Affinity Gates) were never ablation-tested. v7.14 confirmed that the architecture they constituted does not outperform RAG on questions designed to exercise it.

If reimplementing from scratch: **do not add a v6.6-equivalent layer.** The temptation will arise — your synthesis answers will occasionally be wrong, and someone (likely an AI auditor) will propose "enforcing strict domain laws at query time." Resist this. The same problem can be addressed at extraction time, where the v5.4 `OntologyValidator` already produces a clean graph.

---

## 14. The Minimum Viable Rebuild (MVR) Feature List

If you reimplement from scratch with everything marked KEEP, you get a system that:

**Ingestion**:
- Reads atomic markdown files with YAML frontmatter
- Validates edges at extraction time against a simple `allowed_matrix` + `negative_constraints` schema
- Auto-corrects common LLM extraction errors (e.g., direction flips)
- Resolves duplicate concepts via vector similarity
- Caches compilations by file hash
- Caches glossary terms (5min → 3sec dev loop)
- Warns if any LLM is on CPU offload

**Storage**:
- SQLite graph store with citation-count tracking
- Qdrant vector store with mxbai-embed-large embeddings
- BFS-with-decay primitive

**Query**:
- Fast model extracts intent (backward/forward/both) and entities from the query
- Vector search per entity → top-2 hits each → up to 5 entry nodes; fallback to global vector search if nothing found
- BFS with weight_decay 0.85-0.90, max_depth 3-4, direction set by intent
- Plain-text context block: entities + causal pathways
- Deep model synthesizes with: "Knowledge Graph Context: {ctx}\n\nUser Query: {q}\n\nInstructions: {synthesis_rules}"
- Output enforces Final Answer Block YAML contract for numeric questions

**Tooling**:
- yaml_linter, corpus_audit, trace_callback, report-json output
- baseline_rag_ablation.py — *implement this on day one* so every architectural change can be tested against the simple-RAG baseline immediately

**Estimated size**: ~1500-2000 LOC total. Down from v7.14's ~6000+ LOC. About **65-70% smaller**.

Performance vs v7.14 on the existing benchmark: **expected to be equivalent or better**, since the v7.14 added complexity did not produce discrimination value over its predecessors.

Performance vs RAG: **expected to tie**, since v7.14 already showed RAG performance is the ceiling on this corpus, and the simplified architecture would not introduce new behaviors that beat RAG.

---

## 15. Carryforward Lessons (Not Features, But Worth Banking)

These are not features in the code, but architectural disciplines learned through the v6-v7 arc that should govern any future rebuild:

1. **Pre-commit thresholds before measurement.** Define "what counts as success" before generating the data. Otherwise interpretation drifts to fit results.
2. **Single-variable phases.** Don't bundle algorithmic changes with corpus changes. Attribution becomes muddy.
3. **AI in coach mode misses null hypothesis.** Force adversarial framing on architectural reviews.
4. **README/code drift is silent and accumulates.** Periodic external audits catch it.
5. **AI-suggested elaboration biases toward more code, more sprints, more docs.** Token economy.
6. **Evaluation infrastructure is the gating capability.** Build baselines first; algorithms second.
7. **Closure is harder than iteration.** Personality patterns (Insights Green=low) make this acute; explicit completion gates required.
8. **AI-driven roadmaps lock themselves in.** Watch for README directives that tell future AI sessions not to question the architecture.
9. **The simple architecture you remember probably worked.** Forks should start there, not at the most recent "almost working" state.
10. **Tests must require the feature they're testing.** A benchmark dominated by single-concept lookups cannot discriminate cross-pillar reasoning.

These ten lessons are worth more than any specific feature in the codebase. They transfer to FilterDesigner 2, future projects, and AI-assisted development generally.

---

**End of report.**
