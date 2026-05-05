# Architecture Glossary (v6.7)

---

## 1. Knowledge Representation

**Knowledge Intermediate Representation (KIR) v6.7**
The internal structured schema for all extracted hardware engineering entities. Defined in `ir/schema.py` via Pydantic v2. Every node carries `layer`, `functional_role`, `domain`, and `context_scope` fields.

- **Node Types:** `ConceptNode` (principles/components), `PatternNode` (verified design solutions), `FailureNode` (hazards/symptoms/anti-patterns).
- **RelationEdge:** Probabilistic directed link between two nodes. Carries `confidence` (LLM-assigned), `weight` (computed consensus), `citation_count`, `context_scope`, and `reasoning` (white-box justification).

**Probabilistic Knowledge Graph (PKG)**
A hybrid database where relationships are mathematical probabilities, not binary facts. Edges survive or die through consensus accumulation and law enforcement.

**`contradicts` Relation**
First-class relation type for cross-domain conflicts. Example: Clock Gating is a standard ASIC power pattern but an FPGA anti-pattern — the engine emits a `contradicts` edge between them. These edges are *never* pruned by ontology laws; they are the primary arbitration signal.

---

## 2. Consensus Math

**Additive Bonus Consensus Formula (v7)**
`weight = min(1.0, confidence + 0.05 * (n_sources - 1))`

Each additional corroborating source adds a flat +0.05 bonus to the extractor's calibrated confidence. This preserves the distribution the extractor emits (unlike the previous logarithmic and Bayesian formulas which collapsed 100% of edges into the ≥0.90 bucket) while giving multi-source agreement a meaningful but proportionate boost.

Examples:
- `confidence=0.95, n=1 → 0.95` (physical law, unchanged)
- `confidence=0.85, n=2 → 0.90` (strong consensus)
- `confidence=0.70, n=2 → 0.75` (Medium band, plausible)
- `confidence=0.65, n=1 → 0.65` (Low band, single weak source)

Previous formulas (archived):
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

## 3. Physics-Aware Hierarchy

**Layer Rank System**
Defined in `domain_schema.json`. Enforces causality direction: lower ranks cause higher ranks, never the reverse.

| Layer | Rank |
|---|---|
| physics | 0 |
| timing | 1 |
| architecture | 2 |
| rtl | 3 |

In a `root_cause` query, only nodes with rank ≤ 1 (physics/timing) may be causal sources for `causes` edges.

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

**Intent-Aware Traversal**
Before the graph walk, `phi4:14b` classifies the query intent and extracts entities and functional role:
- `root_cause` → backward BFS (what caused this?)
- `fix` / `alternative` → forward BFS (what does this enable?)
- `explanation` → bidirectional BFS

**Functional Role Filtering**
Nodes are tagged with a `functional_role` (e.g., `power`, `reset`, `timing`). During candidate scoring, nodes from mismatched roles are penalized: a `reset`-tagged node gets a 0.1× score multiplier when the query targets `power` context. Prevents "Consensus Gravity" — high-citation unrelated nodes pulling the traversal off-topic.

**Consensus-Boosted Retrieval**
Candidate nodes are scored as: `score = (vector_score × 0.4) + (consensus_metric × 0.6)`. This weights confirmed knowledge over raw semantic similarity.

**Decayed Subgraph**
BFS traversal where edge weight decays by a factor (0.90) per hop. Edges are deduplicated by `edge["id"]` to prevent the same relation from appearing multiple times at different traversal depths.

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
| Analysis | `phi4:14b` | Fast intent/entity/role classification per query |
| Synthesis | `deepseek-r1:14b` | Deep reasoning over evidence matrix |
| Embeddings | `mxbai-embed-large` | Semantic vector generation (GPU batch via Qdrant) |

Using `phi4:14b` for analysis saves ~4 minutes per 13-question batch by avoiding `<think>` token overhead on simple JSON tasks that do not require chain-of-thought.

---

## 8. Ingestion Concepts

**Docling ETL**
Layout-aware PDF parsing that extracts text, Markdown tables, and architectural schematics (saved as image assets). Handles multi-column PDFs and complex figure layouts.

**Semantic Cosine Chunking**
Groups sentences into "atomic idea" chunks based on cosine similarity drops between rolling centroid embeddings. Uses numpy-vectorized operations for centroid accumulation and similarity calculation. Hardware-safe regex preserves tokens like `1.2V` and `DDR4`.

**Deterministic Edge Hashing**
Edge IDs are MD5 hashes of `source_relation_target`. Ensures identical LLM extractions across multiple chunks merge into the same edge row rather than creating duplicates, eliminating `UNIQUE constraint failed` SQLite errors.

**Glossary Protection**
Nodes extracted from `glossary.md` are tagged as canonical. They take precedence over conflicting dataset extractions and are never overwritten during incremental runs.

**Batch Upsert**
All nodes from a compilation batch are written to SQLite in a single `executemany` call and to Qdrant in a single HTTP batch request. Eliminates N×(network round-trip + embedding) overhead per batch.
