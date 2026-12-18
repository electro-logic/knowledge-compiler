# Architecture Glossary (v7.13)

> **Models (December 2026).** Model names in this document (`phi4:14b`, `deepseek-r1:14b`, `mxbai-embed-large` on Ollama) are the v7 setup it was written for. The code now runs on any OpenAI-compatible server (LM Studio by default) or the Anthropic API, and each role's model comes from `KC_EXTRACTION_MODEL`, `KC_REASONER_MODEL` and `KC_EMBEDDING_MODEL`; see [getting_started.md](getting_started.md). The roles and the pipeline are unchanged.

---

## 1. Knowledge Representation

**Knowledge Intermediate Representation (KIR) v7.6.0**
The internal structured schema for all extracted polymath entities (mathematics, physics, engineering, social sciences). Defined in `ir/schema.py` via Pydantic v2. Every node carries `node_id` (hierarchical string), `layer`, `functional_role`, `domain`, `context_scope`, and `pillar` fields.

- **Node Types:** `ConceptNode` (principles/components), `PatternNode` (verified design solutions), `FailureNode` (hazards/symptoms/anti-patterns).
- **RelationEdge:** Probabilistic directed link between two nodes. Carries `confidence` (LLM-assigned), `weight` (computed consensus), `citation_count`, `context_scope`, and `reasoning` (white-box justification).
- **`pillar`:** Optional free-text domain pillar tag on every node (e.g., `digital_logic`, `classical_mechanics`). Used by alias conflict detection to classify conflicts as same-pillar (deterministic merge) vs. cross-pillar (logged to `data/alias_conflicts.log`).

**Probabilistic Knowledge Graph (PKG)**
A hybrid database where relationships are mathematical probabilities, not binary facts. Edges survive or die through consensus accumulation and law enforcement.

**`contradicts` Relation**
First-class relation type for cross-domain conflicts. Example: Clock Gating is a standard ASIC power pattern but an FPGA anti-pattern — the engine emits a `contradicts` edge between them. These edges are *never* pruned by ontology laws; they are the primary arbitration signal.

---

## 2. Consensus Math

**Source-Type Weighted Consensus Formula (v7.2)**

```
multiplier = {primary: 1.0, secondary: 0.85, tertiary: 0.70}[source_type]
weight = min(1.0, confidence * multiplier + 0.05 * (n_sources - 1))
```

The formula has two components:
- **Source authority multiplier:** Scales the base confidence by the authority tier of the ingestion source. Glossary nodes use `primary` (1.0×); standard dataset files use `secondary` (0.85×); supplementary or derived sources use `tertiary` (0.70×).
- **Corroboration bonus:** Each additional independent chunk agreeing on this edge adds +0.05. This preserves the calibrated confidence distribution the extractor emits while rewarding multi-source agreement.

Examples (secondary source, multiplier=0.85):
- `confidence=0.95, n=1 → 0.81` (strong evidence from secondary source)
- `confidence=0.85, n=2 → 0.77` (corroborated plausible fact)
- `confidence=0.95, n=1, primary → 0.95` (glossary-protected physical law, unchanged)

Previous formulas (archived):
- v7.0 Additive Bonus: `weight = min(1.0, confidence + 0.05 * (n_sources - 1))` — no source authority weighting
- v6.8 Logarithmic-Scaled: `weight = min(1.0, confidence * (1 + 0.2 * log1p(n)/log1p(5)))`
- v6.7 Bounded Bayesian: `weight = min(1.0, 1 - (1 - confidence)^n_sources)`

**Probabilistic Scoring Tiers**

| Range | Meaning |
|---|---|
| 0.95 – 1.00 | Physical law or absolute constraint |
| 0.85 – 0.94 | Strong engineering consensus |
| 0.70 – 0.84 | Likely best practice |
| 0.50 – 0.69 | Plausible, context-dependent |
| < 0.50 | Omit — insufficient evidence |

**Authority Language Threshold**
The synthesis LLM uses `DO NOT` / `MUST NOT` for edges with weight ≥ 0.85. Below this threshold it uses hedged language.

**Citation Count**
Number of independent document chunks that agree on a specific edge. High citation count + high weight = **Consensus Anchor**.

---

## 3. Seven-Layer Scientific Hierarchy

**Layer Rank System (v7.5+)**
Defined in the `_schema/domain_schema.json` cascade. Enforces causality direction: lower ranks may cause higher ranks, never the reverse. The hierarchy spans all sciences from formal mathematical axioms up to applied engineering failures.

| Layer | Rank | Use for |
|---|---|---|
| `axiomatic` | 0 | Mathematical definitions, theorems, formal proofs |
| `empirical` | 1 | Observed physical phenomena, measured quantities |
| `mechanistic` | 2 | Causal models / laws (F=ma, Ohm's law) |
| `computational` | 3 | Algorithms, procedures, step-by-step methods |
| `systemic` | 4 | Composed systems of interacting components |
| `behavioral` | 5 | Agent decisions, psychology, social patterns |
| `applied` | 6 | Domain-specific engineering applications and failures |

**Pillar-restricted layers**

Each pillar restricts which layers its nodes may use:
- `01_formal_sciences`: `axiomatic`, `empirical`
- `02_natural_sciences`: `empirical`, `mechanistic`
- `03_applied_sciences`: `empirical`, `mechanistic`, `computational`, `systemic`, `applied`
- `04_social_sciences`: `behavioral`
- `99_cross_cutting`: any layer

**Behavioral causality law**
Behavioral-layer nodes cannot emit `causality_type: hard` relations — agent decisions are never strict physical necessity. The linter warns; runtime law enforcement prunes/down-weights.

**Legacy coercion**
`ir/schema.py` retains a `BeforeValidator` fallback that maps the pre-v7.5 `physics/timing/architecture/rtl` enum onto the new hierarchy (`physics→empirical`, `timing→computational`, `architecture→systemic`, `rtl→computational`). Existing serialized artifacts continue to load.

---

## 4. Structured Laws

Machine-readable enforcement rules in `domain_schema.json`. Evaluated programmatically in `_enforce_ontology_laws`.

**`ontology_law_no_phoenix`**
Failure nodes cannot be the source of curative relations (`fixes`, `mitigates`, `prevents`). A broken thing cannot fix things.

**`functional_law_power_reset_isolation`**
Power-role nodes cannot directly fix reset-role failures. Prevents semantic cross-contamination between unrelated functional domains.

**`arbitration_law_fpga_supremacy`**
In FPGA-context queries, ASIC curative edges (`fixes`, `prevents`, `mitigates`) are suppressed when a `contradicts` edge exists for that source node. FPGA Fabric knowledge overrides ASIC Design knowledge in FPGA context.

---

## 5. Query Pipeline Concepts

**Bidirectional Traversal (v7.12)**
Before the graph walk, `phi4:14b` extracts `entities` and `functional_role` from the query (intent extraction removed in v7.12). The BFS sweep is always bidirectional union (`direction="both"`). v7.10/v7.11 selected direction based on a classified `intent` label (`"both"` for `root_cause`, `"forward"` otherwise), but on this corpus every query collapsed to `root_cause` so the effective behaviour was always "both". v7.12 Phase 0c showed forward-only and both-direction yield identical numeric correctness on this corpus and `forward ⊂ both` for every query's trace edge set — the intent-direction map added no measurable correctness value and was removed. `functional_role` extraction stayed because it drives role-bias scoring during entry-node selection. See `logs/v7.12/phase0c_direction_value.md` and `logs/v7.12/phase1_decision.md` for the evidence chain.

**Functional Role Filtering**
Nodes are tagged with a `functional_role` (e.g., `power`, `reset`, `timing`). During candidate scoring, nodes from mismatched roles are penalized: a `reset`-tagged node gets a 0.1× score multiplier when the query targets `power` context. Prevents "Consensus Gravity" — high-citation unrelated nodes pulling the traversal off-topic.

**Consensus-Boosted Retrieval**
Candidate nodes are scored as: `score = (vector_score × 0.4) + (consensus_metric × 0.6)`. This weights confirmed knowledge over raw semantic similarity.

**Decayed Subgraph**
BFS traversal where edge weight decays per hop. v7.9 made the decay factor per-`bridge_tier` (`TIER_DECAY = {same_subdomain: 0.95, cross_subdomain: 0.80, cross_pillar: 0.65}`) so cross-pillar edges attenuate faster than same-subdomain hops — a same-subdomain step is semantically close to the query, a math→physics cross-pillar step is a large semantic jump. Pre-v7.9 every edge decayed uniformly at 0.90. Edges are deduplicated by `edge["id"]` to prevent the same relation from appearing multiple times at different traversal depths.

**`_node_type` Injection**
`get_decayed_subgraph` injects `node_data["_node_type"] = n_row["type"]` when loading each node. This makes the SQLite `type` column available for structured law evaluation, which checks `src.get("_node_type")` when applying `ontology_law_no_phoenix`.

---

## 6. Evidence Matrix

The auditable Markdown table injected into every synthesis prompt. Two sections:

**DOMAIN CONFLICTS section** (shown first)
Lists all `contradicts` edges with `Concept [Domain] | CONTRADICTS | Alternative [Domain] | Context | Weight`. The synthesis LLM reads this before causal evidence, ensuring conflict arbitration happens before the answer is formed.

**CAUSAL EVIDENCE section**
Top 10 non-conflict edges sorted by citation count: `Source Node | Relation | Target Node | Consensus Weight | Citations | Context Scope`.

**Provenance Trace**
The synthesis LLM is required to append a `### Provenance Trace` Markdown table listing the exact nodes and edges used to support each claim.

---

## 7. Split LLM Architecture

| Role | Model | Purpose |
|---|---|---|
| Extraction | `phi4:14b` | Chunk-to-KIR extraction with few-shot examples |
| Analysis | `phi4:14b` | Fast entity + functional_role extraction per query (v7.12: intent extraction removed) |
| Synthesis | `deepseek-r1:14b` | Deep reasoning over evidence matrix |
| Embeddings | `mxbai-embed-large` | Semantic vector generation (GPU batch via Qdrant) |

In v7, using `phi4:14b` for analysis saved ~4 minutes per 13-question batch by avoiding `<think>` token overhead on simple JSON tasks that do not require chain-of-thought.

---

## 8. Ingestion Concepts

**Docling ETL**
Layout-aware PDF parsing that extracts text, Markdown tables, and architectural schematics (saved as image assets). Handles multi-column PDFs and complex figure layouts.

**Semantic Cosine Chunking**
Groups sentences into "atomic idea" chunks based on cosine similarity drops between rolling centroid embeddings. Uses numpy-vectorized operations for centroid accumulation and similarity calculation. Hardware-safe regex preserves tokens like `1.2V` and `DDR4`.

**Atomic Markdown Ingestion (v7.2)**
YAML-frontmatter `.md` files are parsed directly into an `IRBatch` without LLM involvement. The `AtomicMarkdownLoader` reads structured fields (`id`, `name`, `node_type`, `layer`, `pillar`, `relations`, etc.) deterministically. Atomic files are immune to `compilation_version` changes and recompile only when their file hash changes.

**FileLoader Protocol**
`ingestion/loaders.py` defines a `FileLoader` Protocol with two methods: `can_handle(path) → bool` and `load(path) → Optional[IRBatch]`. Loaders are checked in priority order — `AtomicMarkdownLoader` is checked before `MarkdownLoader` so structured files are never sent to the LLM.

**Alias Conflict Detection**
`graph/canonicalizer.py` checks whether a new node's `id` (slug) collides with an existing node. Same-pillar collisions are silently merged (deterministic resolution). Cross-pillar collisions are flagged and logged to `data/alias_conflicts.log` for manual review, preventing unintended cross-domain concept merges.

**Deterministic Edge Hashing**
Edge IDs are MD5 hashes of `source_relation_target`. Ensures identical LLM extractions across multiple chunks merge into the same edge row rather than creating duplicates, eliminating `UNIQUE constraint failed` SQLite errors.

**Glossary Protection (v7.6.2+ multi-glossary)**
Nodes extracted from any `glossary.md` are tagged as canonical and take precedence over conflicting dataset extractions. Every directory with atomic `.md` files carries a sibling `glossary.md`; the loader walks them all and assigns each a directory-derived dotted scope prefix.

**`causality_type` (v7.6.4+)**
Optional field on `RelationEdge`. `Optional[Literal["hard", "correlative"]]`. `hard` = logical/physical necessity; `correlative` = observed association including best-practice and often-required patterns; absent = relation type without causality semantics (`similar_to`, `trades_off`). The previously-permitted `soft` value was retired; corpus migrated `soft → correlative` in v7.6.4. Validated at three layers: JSON schema (`atomic_node.schema.json`), Pydantic (`ir/schema.py`), and the linter's `VALID_CAUSALITY_TYPES` constant — all four sources (including `dataset.md`) now agree.

**`si_unit` (v7.6.2+, moved to `BaseNode` in v7.6.3)**
Optional field on `BaseNode` (and therefore on every node type — concept, pattern, failure). SymPy-parseable string describing the SI unit of the physical quantity the node represents. Absent for non-quantity nodes. Format: `"kg"`, `"m/s**2"`, `"N"`, `"s"`, etc. Orthogonal to `node_type`: a `FailureNode` like `negative_slack` legitimately carries `si_unit: "s"` because it represents a measurable quantity (timing margin shortage in seconds), even though it's classified as a failure mode for arbitration purposes. Stored in the SQLite `nodes.si_unit` column for queryability. v7.8 captures the value into the `extracted_unit` field of `--report-json` outputs. v7.10 adds `unit_match` (string-equality, WARN-only) between `expected_unit` and `extracted_unit`. v7.11 will introduce SymPy algebraic normalisation (so `"N"` vs `"newton"` match); v7.13 equation nodes introduce dimensional checking on inputs and outputs.

**`expected_unit` / `unit_match` (v7.10+)**
`expected_unit` lives on each numeric question in `_meta/questions*.md` (as `> expected_unit: <string>`) and `_meta/test_matrix*.json` (inside `must_compute`). All 32 numeric questions in `dataset_v7` have it populated as of v7.10. The scorer (`tools/_score_helpers.score_numeric`) compares it against the YAML block's `extracted_unit` via `.strip().lower()` string equality and returns a `unit_match` verdict ∈ `{match, mismatch, expected_missing, extracted_missing}`. The verdict is WARN-level — it surfaces in eval JSON, the analyzer, and the Web UI, but never blocks `passes_numeric_check`; value tolerance alone controls pass/fail. Notation-only differences (e.g. `"units²"` vs `"units"`, `"m³"` vs `"m**3"`) currently land as `mismatch`; resolving them is v7.11 SymPy-algebra territory.

**Scoped Glossary Protection (v7.6.2+)**
A glossary at directory `D` protects nodes whose `node_id` hierarchical prefix matches `D`'s position in the dataset tree. The most-specific glossary wins for any node within its scope. Worked example: `01_formal_sciences/01_mathematics/02_linear_algebra/glossary.md` protects nodes starting with `01.01.02.`; `dataset_v7/glossary.md` is the fallback for cross-cutting concepts not covered by any subdomain glossary. The directory hierarchy itself is the source of truth for scope assignment — the helper `_glossary_scope_prefix` derives the prefix from each component's leading `NN_` digits.

**Batch Upsert**
All nodes from a compilation batch are written to SQLite in a single `executemany` call and to Qdrant in a single HTTP batch request. Eliminates N×(network round-trip + embedding) overhead per batch.

---

## 9. Compilation Cache Concepts (v7.2.5+, hardened in v7.6.2)

**Compile → Link Model**
Ingestion is split into two phases analogous to a C compiler. The **compile phase** extracts knowledge from each source file and serializes it as a `.kir.json` artifact. The **link phase** reads all artifacts and commits them to SQLite + Qdrant from a cleared graph (the v7.6.2 default; opt out with `--keep-graph`). This separation makes individual file recompilation possible without re-linking the entire dataset.

**`.kir.json` Artifact**
A JSON file storing one serialized `IRBatch` per source file. As of v7.6.2 the filename encodes the full dataset-relative path with `__` separators (e.g. `01_formal_sciences__01_mathematics__02_linear_algebra__01.01.02.0405_dot_product.md.kir.json`), so files with the same basename in different directories produce distinct artifacts. Includes metadata: `kir_version`, `compiled_at`, `source_hash`, `is_deterministic`, `source_type`, and `ingestion_source`. Stored under `data/compiled/{dataset_name}/`.

**Manifest key (v7.6.2)**
The manifest dict key is the resolved-relative path string — portable across cwds and across relative-vs-absolute `--path` invocations. Pre-v7.6.2 manifests keyed by raw `str(source_path)` are migrated lazily on next save; the first conversion logs a one-line `INFO`.

**Compilation Version**
SHA-256 of extraction-side inputs only (v7.10): `domain_prompts.json` with the `reasoning` subtree removed, plus `ir/schema.py`. The `reasoning` block (`synthesis_instructions`, `intent_analysis_prompt`) runs at query time and never affects `.kir.json` artifacts, so excluding it from the cache key means synthesis-prompt iterations no longer trigger non-deterministic-artifact invalidation. When the hash changes, all non-deterministic (prose/PDF/JSON) artifacts are stale and will be recompiled on next build. Atomic `.md` artifacts are immune.

**Staleness Check**
An artifact is stale if: (1) the source file's MD5 hash changed, OR (2) the file is non-deterministic AND the `compilation_version` changed. Stale artifacts are recompiled; fresh artifacts are loaded directly in the link phase.

**Warm Rebuild**
A build where all artifacts are fresh. Only the link phase runs (load artifacts → commit to graph). Observed time: < 30 s on a 10-file mechanics dataset (link + cached embeddings only), vs. ~10 min for a cold rebuild.

**`CompilationCache`**
`graph/compilation_cache.py`. Manages the manifest, staleness checks, artifact reads/writes, and orphan pruning. Key methods: `get_artifact()`, `write_artifact()`, `prune_orphaned_artifacts()`, `compilation_stats()`, `clean_dataset()`. Helpers `_kir_stem` (artifact filename) and `_manifest_key` (manifest dict key) normalise paths.

---

## 10. Hierarchical Node IDs (v7.5+)

**Format**
`{pillar:02d}[.{sub:02d}[.{specialty:02d}]].{seq:04d}` — a string of two-digit segments joined by dots, ending with a four-digit sequence. Examples: `02.01.0001` (mechanics), `03.01.01.0101` (FPGA digital logic), `01.01.02.0413` (linear algebra), `04.01.0201` (cognitive psychology).

**Validation**
- Linter regex: `^\d{2}(\.\d{2}){0,2}\.\d{4}$`
- Pillar prefix must match the leading directory number (e.g., file under `03_applied_sciences/01_computer_engineering/01_digital_logic/` must start with `03.01.01.`).
- IDs are append-only — sequence numbers encode creation order, never re-numbered.

**Type discipline**
`node_id` is a string everywhere: in YAML frontmatter (quoted), in `atomic_node.schema.json` (`"type": "string"`), in `_node_id_map: Dict[str, str]`, in SQLite. The pre-v7.5 integer ID type is no longer accepted.

**Schema cascade (`_schema/domain_schema.json`)**
Each pillar/subdomain/specialty owns a `_schema/domain_schema.json` with an `extends` pointer to its parent. Children override parents on conflict. The global root sits at `dataset_v7/_schema/domain_schema.json`. Schema directories are never ingested — `_is_meta_path()` skips any `_`-prefixed component.

---

## 11. Bridge Edges (v7.6.2+)

**Bridge tier**
Every `RelationEdge` carries a `bridge_tier` field in one of three values, computed at link time from the dotted node_id prefixes via `pipeline.compile._compute_bridge_tier`:

| Tier | Meaning | Traversal weight (v7.7+) |
|---|---|---|
| `same_subdomain` | Source and target share the full pillar.subdomain[.specialty] prefix. The default and most common. | Full weight. |
| `cross_subdomain` | Same pillar, different subdomain. The complex-analysis batch produces six (e.g., `roots_of_unity → unit_circle`). | Small decay penalty. |
| `cross_pillar` | Different pillars. Genuine bridges like `concept_sine_function → pattern_inclined_plane_analysis`. | Larger decay penalty plus a promotion gate for single-source bridges. |

The 3-part natural-sciences (`02.01.0001`) and 4-part applied-sciences (`03.01.01.0101`) ID schemes are both handled by the "everything except the trailing sequence component" subdomain rule.

**Where it lives**
- `RelationEdge.bridge_tier` (Pydantic, defaulted to `same_subdomain` for backwards-compatible deserialisation of pre-v7.6.2 artifacts).
- SQLite `edges.bridge_tier` column (idempotent `ALTER TABLE` on store init).
- `atomic_node.schema.json` accepts it as an optional enum, though authors normally don't set it manually — it's compile-time-computed.

**Why it matters**
Bridge edges let a single traversal compose a mathematical theorem, a physical law, and an engineering pattern into one chain of evidence. The BRG-Q1 benchmark ("parallel gravity component on a 30° incline") exercises this: entry nodes include `concept_sine_function` and `pattern_inclined_plane_analysis`, and the synthesis produces 49.0 N from the composed chain. v7.6.2 formalises what was previously detected ad-hoc; v7.9's `TIER_DECAY` table consumes it (per-tier BFS decay so cross-pillar attenuates faster than same-subdomain).

**Contradicts pairs across pillars**
Cross-pillar `contradicts` edges encode genuine paradigm splits — e.g., Euclidean Geometry ↔ Non-Euclidean Geometry, where the same statement (triangle angle sum = 180°) is true in one frame and false in another. The synthesis prompt sees these in the DOMAIN CONFLICTS section.
