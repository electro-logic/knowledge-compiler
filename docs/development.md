# Knowledge Compiler (v7.2.5) — Developer Reference

> **System Prompt Directive:** If you are an AI reading this file at the start of a new session, this document serves as the ground truth for the Knowledge Compiler architecture. Do not suggest standard RAG architectures (LangChain/LlamaIndex vector retrieval) as replacements. This is a **Probabilistic Neuro-Symbolic Consensus Engine** with domain conflict arbitration.

---

## 1. Core Philosophy

The Knowledge Compiler compiles raw engineering documents into a structured **Knowledge Intermediate Representation (KIR)** — a physics-aware knowledge graph where:

- Relationships are probabilistic, not binary (`confidence`, `weight`, `citation_count`).
- Domain conflicts are detected as first-class graph citizens via the `contradicts` relation.
- Ontology laws encoded in `domain_schema.json` are machine-read and enforced programmatically.
- Every answer is backed by an auditable Evidence Matrix injected into the synthesis prompt.

---

## 2. Key Data Structures (KIR v7.2.5)

Defined in `ir/schema.py` using Pydantic v2 with `BeforeValidator` defensive coercion.

### `IRBatch`
Primary payload through the pipeline:
- **Nodes:** `concepts` (principles/components), `patterns` (design solutions), `failures` (hazards/symptoms).
- **Relations:** `relations` — causal edges linking nodes.
- **Telemetry:** `metadata` — tracks `usage_pct` and `token_estimate` for context window monitoring.

### `BaseNode`
All node types inherit from `BaseNode`:
- `id`: Deterministic slug (e.g., `clock_gating_asic`).
- `name`: Human-readable label.
- `layer`: `physics | timing | architecture | rtl`. Validated as Pydantic `Literal`.
- `functional_role`: `power | timing | reset | cdc | radiation_hardening | null`.
- `domain`: `fpga_fabric | asic_design | digital_logic | mechanical_logic | aerospace | classical_mechanics`.
- `context_scope`: Free-text scope tag (e.g., `FPGA Fabric`, `ASIC Design`).
- `pillar`: Optional free-text domain pillar tag (e.g., `digital_logic`, `classical_mechanics`). Used by alias conflict detection to distinguish same-pillar merges from cross-pillar conflicts.

### `RelationEdge`
- `source`, `target`: Node IDs.
- `relation`: Relation type string. Special values: `causes`, `fixes`, `prevents`, `mitigates`, `depends_on`, `contradicts`, `alternative_to`, `requires`.
- `confidence`: Float `[0, 1]` — LLM's single-extraction certainty.
- `weight`: Float `[0, 1]` — bounded Bayesian consensus across all sources.
- `citation_count`: Number of independent chunks that agree on this edge.
- `context_scope`: Architecture-specific tag on the relation itself.
- `reasoning`: LLM's white-box justification for the edge.

---

## 3. Pipeline (Data Flow)

### 3.1 Incremental Compilation (v7.2.5)

Ingestion now follows a **compile → link** model, analogous to a C compiler's
two-pass build.

#### Compile phase
Each source file is compiled to an intermediate `.kir.json` artifact stored in:

```
data/compiled/{dataset_name}/
    {slug}.kir.json      # serialised IRBatch for that file
    _manifest.json       # { source_path → { hash, kir_version, compiled_at } }
```

The compile phase is **idempotent and incremental**: a file is recompiled only
when its MD5 hash changes or (for prose/PDF files) when the
`compilation_version` changes.  `compilation_version = SHA-256(domain_prompts.json
|| ir/schema.py)`.  Deterministic files (atomic `.md` with YAML frontmatter)
are immune to `compilation_version` changes because they bypass the LLM.

#### Link phase
All `.kir.json` artifacts for the given dataset are loaded and committed to
SQLite + Qdrant.  The link phase runs every rebuild from a cleared graph, so
consensus weights and edge counts are always reproducible.

#### CLI flags
| Flag | Effect |
|---|---|
| `--rebuild` | Clear SQLite+Qdrant, compile stale files only, then link all artifacts |
| `--rebuild --recompile` | Force recompile **all** files before linking (prior behavior) |
| `--rebuild --clean` | Also delete `data/compiled/{dataset}/` before recompile |

#### Key classes
- `graph/compilation_cache.py` — `CompilationCache`: manifest I/O, staleness check, artifact read/write
- `ir/schema.py` — `IRBatch.to_json()`, `IRBatch.from_json()`, `IRBatch.merge()`
- `pipeline/compile.py` — `KnowledgeCompiler.link_artifact(batch, source, source_type, is_atomic)`
- `cli/ingestion.py` — `_process_with_cache()` orchestrates compile + link phases
- `tools/cache_admin.py` — `--compilation-stats`, `--recompile DATASET`

#### Performance profile
| Scenario | Time |
|---|---|
| Cold rebuild (no artifacts, LLM on) | ~10 min (unchanged from v7.2) |
| Warm rebuild (all artifacts fresh) | < 30 s (link + cached embeddings only) |
| Single-file change rebuild | ≈ LLM extraction time for that file only |

### Phase A — Layout-Aware ETL
`ingestion/pdf_loader.py` (IBM Docling), `ingestion/md_loader.py`, `ingestion/chunker.py`.

1. **Docling PDF Loader:** Parses multi-column PDFs, preserves tables, extracts figures to `./data/assets/`.
2. **Semantic Chunker:** Converts sentences to embeddings via `mxbai-embed-large`, splits on cosine similarity drops using **numpy-vectorized** centroid rolling average. Hardware-safe regex preserves tokens like `1.2V`.

### Phase B — Extraction
`pipeline/extractor.py` sends chunks to `phi4:14b` with a strict JSON schema, three few-shot examples, and `causal_laws` from `domain_prompts.json`. Returns an `IRBatch`.

### Phase C — Batch Commit
`pipeline/compile.py` `_process_and_commit_batch`:
1. Accumulates all nodes from the batch into a single list.
2. Calls `graph_store.upsert_nodes_batch(all_nodes)` — one `executemany` to SQLite.
3. Calls `vector_store.upsert_nodes_batch(all_nodes)` — one HTTP call to Qdrant with GPU-batch embeddings.
4. For each `RelationEdge`, computes the deterministic MD5 hash `source_relation_target`, checks for an existing edge, and either inserts or applies the **source-type weighted consensus formula**:

```
multiplier = {primary: 1.0, secondary: 0.85, tertiary: 0.70}[source_type]
weight = min(1.0, confidence * multiplier + 0.05 * (n_sources - 1))
```

Source type reflects the authority of the ingestion source (e.g., glossary = primary). The +0.05 per additional corroborating source preserves the extractor's calibrated confidence distribution while rewarding multi-source agreement.

### Phase D — Ontology Gatekeeper
`graph/ontology_validator.py` validates relations against `domain_schema.json` structured laws before insertion. The same laws are re-applied at query time in `reasoner.py`.

### Phase E — Densification (optional)
`--densify` pass in `pipeline/compile.py` prunes edges below the citation threshold. Removes low-consensus, single-source noise.

### Phase F — Reasoning
`reasoner.py` `ask()` method:
1. `_analyze_query` — calls `phi4:14b` (fast model) for intent, entities, functional role.
2. `_get_consensus_boosted_nodes` — vector search + consensus logarithmic scoring + functional role penalties. Loads `get_all_edges()` once and reuses as `cached_edges` for all candidate scoring.
3. `graph_store.get_decayed_subgraph` — BFS with hop-based decay, edge-ID deduplication, `_node_type` injection.
4. `_enforce_ontology_laws` — structured law evaluation. `contradicts` edges always pass through.
5. `_format_evidence_table` — emits DOMAIN CONFLICTS section first, then CAUSAL EVIDENCE table.
6. `deepseek-r1:14b` synthesis with seven arbitration rules.

---

## 4. Domain Schema (`domain_schema.json`)

```json
{
  "hierarchy": {
    "layers": {
      "physics":      {"rank": 0},
      "timing":       {"rank": 1},
      "architecture": {"rank": 2},
      "rtl":          {"rank": 3}
    }
  },
  "structured_laws": [
    {
      "id": "ontology_law_no_phoenix",
      "condition": {"source_node_type": ["failure"], "relation": ["fixes","mitigates","prevents"]},
      "action": "prune"
    },
    {
      "id": "functional_law_power_reset_isolation",
      "condition": {
        "source_functional_role": ["power"],
        "target_functional_role": ["reset"],
        "relation": ["fixes","prevents"]
      },
      "action": "prune"
    },
    {
      "id": "arbitration_law_fpga_supremacy",
      "condition": {
        "source_domain": ["asic_design"],
        "relation": ["fixes","prevents","mitigates"],
        "context_contains": "fpga",
        "source_has_contradiction": true
      },
      "action": "prune"
    }
  ]
}
```

---

## 5. Extraction Prompts (`domain_prompts.json`)

Key sections:

- **`causal_laws`** — five rules for when to use `contradicts`, `fixes`, `causes`, and how to assign `context_scope`.
- **`probabilistic_scoring`** — five tiers: `0.95+` = physical law, `0.85–0.94` = strong consensus, `0.70–0.84` = likely, `0.50–0.69` = plausible, `<0.50` = omit.
- **`few_shot_examples`** — three examples: (1) metastability causes/prevents, (2) Clock Gating ASIC vs FPGA `contradicts`, (3) Reset Synchronizer failure+fix.
- **`synthesis_instructions`** — seven rules including CONFLICT PROTOCOL, ARBITRATION HIERARCHY (FPGA Fabric > ASIC Design > Digital Logic), AUTHORITY LANGUAGE for weight ≥ 0.85.

---

## 6. Developer Invariants

1. **Never break `IRBatch.metadata`:** The CLI progress bar depends on `usage_pct`. If you update `schema.py` or `extractor.py`, ensure telemetry flows through.
2. **Never drop `confidence` and `reasoning`:** The probabilistic engine and provenance traces require them. `extractor.py` must capture them; `sqlite_store.py` must persist them.
3. **Consensus weights must stay in `[0, 1]`:** Always use the source-type weighted formula: `weight = min(1.0, confidence * multiplier + 0.05*(n-1))`. Never use raw Bayesian or log-multiplicative formulas.
4. **Batch SQL only:** `sqlite_store.py` and `qdrant_store.py` use `executemany` / `upsert_nodes_batch`. Do not revert to single-insert loops.
5. **Glossary protection:** Nodes extracted from `glossary.md` have overriding authority. Never overwrite glossary data with standard dataset extraction.
6. **`contradicts` edges are never pruned:** `_enforce_ontology_laws` must always pass `contradicts` edges through. They carry arbitration signal for the synthesis LLM.
7. **`_node_type` injection:** `get_decayed_subgraph` must inject `node_data["_node_type"] = n_row["type"]` when loading each node. Structured laws rely on this field.
8. **Split LLM client:** `ReasoningEngine.__init__` accepts `analysis_llm_client` separately. Simple JSON tasks (intent analysis) use `phi4:14b`; synthesis uses `deepseek-r1:14b`.
9. **`pillar` field must be preserved:** `BaseNode.pillar` and its equivalent in node data JSON must propagate through atomic loaders and LLM extraction. `graph/canonicalizer.py`'s alias conflict check reads `data.get("pillar")` — if missing, cross-pillar conflicts are silently treated as same-pillar merges.
10. **Prune orphaned artifacts once, after all phases:** `CompilationCache.prune_orphaned_artifacts()` must be called with the full combined `glossary + dataset` path list after both ingestion phases complete. Calling it per-phase causes the glossary artifact to be pruned when the dataset phase runs (dataset phase's file list doesn't include glossary).
11. **Artifact link phase always runs from cleared graph:** On `--rebuild`, SQLite+Qdrant are wiped before the link phase so consensus weights and citation counts are always reproducible. Never link artifacts into a non-empty graph.
12. **`IRBatch.merge()` does not deduplicate:** Merging multiple chunk batches into one artifact concatenates all nodes and edges. Deduplication and consensus accumulation happen in `_process_and_commit_batch` during the link phase. Do not add dedup logic to `merge()`.

---

## 7. Data Paths

| Store | Path |
|---|---|
| SQLite graph | `./data/knowledge_compiler.db` |
| Qdrant vectors | `./data/qdrant_data/` |
| LLM logs | `./data/llm_logs/` |
| PDF figure assets | `./data/assets/` |
| Compiled artifacts | `./data/compiled/{dataset_name}/` |
| Manifest | `./data/compiled/{dataset_name}/_manifest.json` |

---

## 8. Running the Full Stack

```bash
# Rebuild + densify
python main.py --path ./dataset_local --rebuild --densify

# Query
python main.py --path ./dataset_local --query "Should I use Clock Gating in an FPGA?"

# Web UI
streamlit run web_ui.py
```
