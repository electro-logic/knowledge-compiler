# 🧠 Knowledge Compiler (v6.7: Grounded Authority)

A modular, autonomous, local-first system that transforms raw engineering documents into a structured, queryable knowledge graph. It moves beyond traditional Vector RAG by acting as a **Probabilistic Neuro-Symbolic Consensus Engine** — compiling text into a Knowledge Intermediate Representation (KIR) that enforces strict domain physics, tracks weighted causal relationships, and mathematically arbitrates industry consensus across conflicting sources.

---

## 💡 The "Aha!" Moment: Standard RAG vs. Knowledge Compiler

Imagine you feed your AI an ASIC manual from 2004 and a modern Xilinx FPGA manual from 2024, then ask: *"Should I use Clock Gating to save power?"*

❌ **Standard RAG (Vector Search):**
> *"Clock gating is an effective way to reduce dynamic power consumption. However, it can also introduce clock skew. You should use it carefully."*
> *(Result: Conflicting, non-committal text snippets that mix architectural domains.)*

✅ **The Knowledge Compiler (v6.7):**
> *"DOMAIN CONFLICT: Clock Gating is standard practice in ASIC design [asic_design] but **CONTRADICTS** Clock Enable (CE) in FPGA fabric [fpga_fabric]. **DO NOT** use Clock Gating in an FPGA. The FPGA routing interconnect cannot guarantee balanced timing for gated clock signals, causing clock skew and metastability (confidence: 0.90, FPGA Fabric context). Use the dedicated Clock Enable (CE) pin instead, which suppresses register updates without altering the clock network."*
> *(Result: Context-aware arbitration with explicit conflict detection, backed by a weighted causal path and enforceable domain laws.)*

---

## 🚀 Core Architecture (The v6.7 Pillars)

### 1. Physics-Aware Layered Hierarchy
The engine enforces "Laws of the Land" via `domain_schema.json`.
- **Layer Ranks:** Defines a rigid causality chain: **Physics (0) ➔ Timing (1) ➔ Architecture (2) ➔ RTL (3)**.
- **Causal Enforcement:** Architectural abstractions are mathematically forbidden from "causing" fundamental physical phenomena.

### 2. Structured Law Enforcement
Domain laws are now machine-readable objects in `domain_schema.json`, not text strings.
- **`ontology_law_no_phoenix`:** Failure nodes cannot be the source of curative relations (`fixes`, `mitigates`, `prevents`).
- **`functional_law_power_reset_isolation`:** Power-role nodes cannot directly fix reset-role failures.
- **`arbitration_law_fpga_supremacy`:** In FPGA-context queries, ASIC curative edges are suppressed when a `contradicts` edge exists for that node.

### 3. Domain Conflict Detection & Arbitration
The v6.7 extraction and reasoning pipeline is built around the `contradicts` relation.
- **Extraction:** Three few-shot examples teach the LLM to detect cross-domain contradictions (e.g., "Clock Gating is an ASIC pattern but an FPGA anti-pattern") and emit a `contradicts` edge.
- **Evidence Matrix:** Conflicting edges appear in a dedicated **DOMAIN CONFLICTS DETECTED** section, shown before causal evidence so the synthesis LLM reads the conflict first.
- **Synthesis Rules:** Seven explicit arbitration rules instruct the model to use authority language (`DO NOT`, `MUST NOT`) and follow a hierarchy: FPGA Fabric > ASIC Design > Digital Logic.

### 4. Source-Normalized Consensus
The graph survives hallucination through multi-source agreement.
- **Bounded Bayesian Update:** `weight = min(1.0, 1 - (1 - confidence)^n_sources)`. Edge weights are always in `[0, 1]`.
- **Deterministic Hashing:** Relations use MD5 hashes (`source_relation_target`) to merge overlapping extractions without key collisions.

### 5. Intent-Aware Functional Filtering
- A fast, lightweight model (`phi4:14b`) classifies query intent and extracts entities.
- The deep reasoning model (`deepseek-r1:14b`) is reserved only for final synthesis.
- Functional roles (`power`, `reset`, `cdc`, etc.) bias retrieval to prevent semantic cross-contamination.

### 6. White-Box Traceability (The Provenance Matrix)
Every answer is fully auditable.
- **Evidence Matrix:** A Markdown table with Source/Target nodes, Consensus Weights, Citation counts, and Context Scope is injected into the synthesis prompt.
- **Conflict Section:** `contradicts` edges appear in a separate arbitration table before causal evidence.
- **Provenance Trace:** The synthesis LLM is required to append the exact edges used to support each claim.

---

## ⚙️ The Pipeline Flow

1. **Ingestion:** `PDFLoader` (via IBM Docling) and `MarkdownLoader` extract text and complex layouts.
2. **Semantic Chunking:** `SemanticChunker` groups sentences by numpy-accelerated centroid drift, protecting hardware-specific regex (e.g., `1.2V`).
3. **Extraction:** LLM generates a structured `IRBatch` (JSON) with `layer`, `domain`, `functional_role`, and `context_scope` on every node and relation. Three few-shot examples cover basic physics, cross-domain contradictions, and failure-fix patterns.
4. **Batch Commit:** Nodes are bulk-upserted to SQLite and Qdrant in a single transaction per chunk (not per node), eliminating per-node HTTP round-trips.
5. **Ontology Gatekeeper:** Relations are validated against `domain_schema.json` structured laws before storage.
6. **Densification:** A pruner pass removes low-consensus, single-source noise from the graph.
7. **Reasoning:** An intent-aware directional walk synthesizes a physics-compliant, arbitrated response using a split fast/deep model architecture.

---

## 🛠️ Tech Stack

| Component | Tool |
|---|---|
| Extraction LLM | Ollama `phi4:14b` |
| Reasoning LLM | Ollama `deepseek-r1:14b` |
| Analysis LLM | Ollama `phi4:14b` (reused, avoids reasoning-model overhead for intent classification) |
| Embeddings | `mxbai-embed-large` via Ollama `/api/embed` (native GPU batch) |
| Vector Store | Qdrant (local persistent) |
| Graph Store | SQLite 3 with WAL journal mode |
| Validation | Pydantic v2 with `BeforeValidator` defensive coercion |
| UI | Streamlit + PyVis |

---

## 🚦 Quick Start

### 1. Install dependencies
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Pull models
```bash
ollama pull phi4:14b
ollama pull deepseek-r1:14b
ollama pull mxbai-embed-large
```

### 3. Build the knowledge graph
```bash
# Full rebuild with densification pass
python main.py --path ./dataset_local --rebuild --densify
```

### 4. Query the authority (CLI)
```bash
python main.py --path ./dataset_local --query "Should I use Clock Gating in an FPGA?"
```

### 5. Launch the dashboard (Web UI)
```bash
streamlit run web_ui.py
```

---

## ⚙️ CLI Reference

```
python main.py [OPTIONS]

Required:
  --path PATH          Directory containing .md, .pdf, or .json dataset files

Build options:
  --rebuild            Delete and rebuild databases from scratch
  --densify            Run the graph densification (pruning) pass after ingestion
  --workers N          Parallel ingestion workers (default: 1)
  --ctx N              LLM context window size in tokens (default: 6144)

Model options:
  --model MODEL        Extraction model (default: phi4:14b)
  --reasoner MODEL     Reasoning model (default: deepseek-r1:14b)
  --embedding MODEL    Embedding model (default: mxbai-embed-large)

Query options:
  --query "QUESTION"   Run a single query and exit
  --batch FILE         Path to a .md file with one question per line
```

---

## 📂 Dataset Format

Place documents in your dataset directory. Supported formats:

| File | Purpose |
|---|---|
| `glossary.md` | Canonical vocabulary — nodes extracted here are "glossary-protected" and override dataset extractions |
| `*.md` | Primary source documents for knowledge extraction |
| `*.pdf` | PDF documents (requires Docling / Tesseract) |
| `*.json` | Pre-extracted KIR batches (bypass LLM, inject directly) |
| `questions.md` | One question per line — auto-runs as batch queries after build |
