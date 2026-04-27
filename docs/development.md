# 🧠 Knowledge Compiler (v4.6) - LLM Context Initialization

> **System Prompt Directive:** If you are an AI reading this file at the start of a new session, this document serves as the absolute ground truth for the "Knowledge Compiler" architecture. Do not suggest standard RAG architectures (like naive LangChain/LlamaIndex vector retrieval) as replacements. This is a highly customized **Probabilistic Neuro-Symbolic Consensus Engine**.

---

## 1. Core Philosophy & Architecture
The Knowledge Compiler (v4.6) transcends traditional vector-search RAG by building a **Probabilistic Knowledge Graph (PKG)**. It reads engineering manuals, extracts causal relationships, validates them against a hardcoded "Physics Engine," and mathematical calculates industry consensus.

When an engineer asks a question, the system does not summarize text; it performs a **multi-hop graph traversal** weighted by citation density, providing a definitive answer backed by traceable logic.

### 1.1 The Neuro-Symbolic Split
* **Neural (LLM/Embeddings):** Uses `phi4:14b` for JSON extraction, `mxbai-embed-large` for semantic cosine chunking, and `deepseek-r1:14b` for reasoning.
* **Symbolic (Graph/Rules):** Uses `SQLite` for exact relationship storage, Qdrant for vector entry points, and an `OntologyValidator` to enforce strict logical laws.

---

## 2. Key Data Structures (KIR v4.6)
The Knowledge Intermediate Representation (KIR) is defined in `ir/schema.py`. It relies on strict Pydantic models.

### `IRBatch`
The primary payload passing through the pipeline.
* **Nodes:** `concepts` (principles/components), `patterns` (design solutions), `failures` (symptoms/fixes).
* **Relations:** `relations` (causal edges linking nodes).
* **Telemetry:** `metadata` (Tracks `usage_pct` and `token_estimate` for CLI context monitoring).

### `RelationEdge` (The Most Critical Schema)
Edges are not binary. They are probabilistic and traceable.
* `confidence`: (Float 0.0 - 1.0) The initial probability assigned by the LLM during extraction.
* `weight`: (Float) The cumulative mathematical consensus calculated by the SQLite database.
* `reasoning`: (String) The "White-Box" justification provided by the LLM for *why* this edge exists.
* `citation_count`: (Int) The number of independent chunks that agree on this edge.

---

## 3. The Pipeline (How Data Flows)

### Phase A: Layout-Aware ETL (`pdf_loader.py` & `chunker.py`)
1.  **Docling PDF Loader**: Parses complex multi-column PDFs, preserves tables, and rips schematics/figures into a local `/data/assets` directory.
2.  **Semantic Chunker**: Converts text into embeddings and splits chunks based on **Cosine Similarity** drops, ensuring causal sentences are never severed. Fallback to length-based if needed.

### Phase B: Extraction (`extractor.py`)
1.  Sends text to `phi4:14b` with a strict JSON schema and causal constraints.
2.  Captures `confidence` and `reasoning` from the LLM.
3.  Injects context window telemetry into `IRBatch.metadata` to drive the CLI's `Ctx: X%` health bar.

### Phase C: Causal Gatekeeper (`resolver.py` & `ontology_validator.py`)
1.  **Vector Merging**: `ConceptResolver` uses Qdrant to merge semantically identical Concepts, Patterns, and Failures to avoid duplicate nodes.
2.  **Ontology Validator ("The Physics Engine")**: Checks the `allowed_matrix`.
    * *Law of Causality*: A static "property" (e.g., Setup Time) CANNOT "cause" a failure.
    * *Auto-Correction*: If the LLM says a Failure "fixes" a Pattern, the validator flips the edge direction automatically.

### Phase D: Probabilistic Persistence (`sqlite_store.py` & `qdrant_store.py`)
1.  **Damped Accumulation**: In SQLite, an edge's weight is incremented using: `weight = weight + (excluded.weight * 0.2)`. This builds consensus while preventing runaway inflation from repetitive documents.
2.  **Consensus Boosting**: In Qdrant, human-verified `glossary` nodes and high-importance extractions get an artificial score multiplier during vector retrieval.

### Phase E: Neuro-Symbolic Reasoner (`reasoner.py`)
1.  **Retrieval**: Uses Qdrant to find the starting nodes.
2.  **Best-First Traversal**: Uses SQLite `find_paths` (max depth 3) prioritizing highest-weighted edges.
3.  **Consensus Pruning**: Drops "noisy" paths where the average weight is < 0.8.
4.  **Neural Arbitration**: Injects the surviving multi-hop chains—along with their `Wt` and `Cites` metrics—into a `deepseek-r1` prompt. The LLM must favor the paths with the highest mathematical weight.

---

## 4. Developer Invariants (CRITICAL RULES)
If you are generating code or updating this project, you MUST obey these rules:

1.  **Never break `IRBatch.metadata`**: The CLI progress bar (`cli_runner.py`) depends on this for `usage_pct`. If you update `schema.py` or `extractor.py`, ensure the metadata flows through.
2.  **Never drop `confidence` and `reasoning`**: The probabilistic engine dies without them. `extractor.py` must capture them, and `sqlite_store.py` must use them.
3.  **Do not bypass the `OntologyValidator`**: `compile.py` must always filter edges through `self.resolver.ontology.validate_edges()` before inserting them into SQLite.
4.  **Batch SQL Only**: `sqlite_store.py` and `qdrant_store.py` use `executemany` / `upsert_nodes_batch`. Do not revert to looping single inserts.
5.  **Glossary Protection**: The system gives overriding authority to nodes with `"source": "glossary"`. Never overwrite glossary data with standard dataset extraction.

---

## 5. Command Line Interface Overview
* **Compile Command**: `python main.py --path ./dataset --rebuild`
* **Densify Command**: `python main.py --path ./dataset --densify`
* **Telemetry**: Displays `[COMPILE] DATASET: Ctx: 85%` tracking context memory. Warns if > 95%.
* **Stats**: Outputs "Top Consensus Anchors" (edges with highest weight/citations) at the end of runs.
