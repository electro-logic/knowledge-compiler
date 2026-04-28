# 🧠 Knowledge Compiler (v6.6: Grounded Authority)

A modular, autonomous, local-first system that transforms raw engineering documents into structured, queryable knowledge graphs. It moves beyond traditional Vector RAG by acting as a **Probabilistic Neuro-Symbolic Consensus Engine**. It compiles text into a Knowledge Intermediate Representation (KIR) that enforces strict domain physics, tracks weighted causal relationships, and mathematically arbitrates industry consensus.

---

## 💡 The "Aha!" Moment: Standard RAG vs. Knowledge Compiler

Imagine you feed your AI an ASIC manual from 2004 and a modern Xilinx FPGA manual from 2024, and then ask: *"Should I use Clock Gating to save power?"*

❌ **Standard RAG (Vector Search):**
> *"Clock gating is an effective way to reduce dynamic power consumption. However, it can also introduce clock skew. You should use it carefully."*
*(Result: Conflicting, non-committal text snippets that mix architectural domains).*

✅ **The Knowledge Compiler (v6.6):**
> *"**Do not use Clock Gating in an FPGA.** While ASIC literature recommends it for power optimization [Context: Mobile ASIC], gating the physical clock tree in an FPGA causes severe clock skew and metastability [Context: FPGA Fabric]. You should implement a synchronous **Clock Enable** pattern instead."*
*(Result: Context-aware arbitration, backed by a weighted causal path and strict domain laws).*

---

## 🚀 Core Architecture (The v6.6 Pillars)

### 1. Physics-Aware Layered Hierarchy
The engine enforces the "Laws of the Land" via `domain_schema.json`.
* **Layer Ranks:** Defines a rigid causality chain: **Physics (0) ➔ Timing (1) ➔ Architecture (2) ➔ RTL (3)**.
* **Causal Enforcement:** High-level abstractions are mathematically forbidden from "causing" fundamental physical phenomena (e.g., Architecture cannot cause Physics).

### 2. Intent-Aware Functional Filtering
The Reasoner uses "The Scalpel" to prevent semantic cross-contamination.
* **Role Tagging:** Nodes are tagged with functional roles (e.g., `power`, `reset`, `timing`).
* **Functional Bias:** Retrieval is biased based on query intent. If you ask about "Power," the system penalizes unrelated high-consensus nodes (like "Reset") to ensure functional relevance.

### 3. Source-Normalized Consensus
The graph survives hallucination through multi-source agreement.
* **Logarithmic Weighting:** Edge weights are boosted based on unique corroborating documents: `Confidence * (1.0 + ln(unique_sources))`.
* **Deterministic Hashing:** Relations use MD5 hashes (`source_relation_target`) to merge overlapping extractions and prevent collisions.

### 4. White-Box Traceability (The Provenance Matrix)
Unlike "black-box" LLMs, every answer is auditable.
* **Evidence Matrix:** Every response is synthesized from a raw Markdown table showing Source/Target nodes, Consensus Weights, and Citation counts.
* **Audit Trace:** A mandatory section at the end of every response lists the exact causal pathways used.

---

## ⚙️ The Pipeline Flow

1.  **Ingestion:** `PDFLoader` (via IBM Docling) and `MarkdownLoader` extract text and complex layouts.
2.  **Semantic Chunking:** `SemanticChunker` groups text by centroid-based topic drift, protecting hardware-specific regex (e.g., "1.2V").
3.  **Extraction:** LLM generates a structured `IRBatch` (JSON) with strict `layer` and `functional_role` tagging.
4.  **Ontology Gatekeeper:** Relations are validated against the schema to drop illegal causality and enforce domain affinity (e.g., Mechanical logic vs. Aerospace hardware).
5.  **Densification:** A pruner pass removes low-consensus, single-source "noise" from the graph.
6.  **Reasoning:** An intent-aware directional walk synthesizes a physics-compliant response.

---

## 🛠️ Tech Stack
* **LLM Backend:** Ollama (`phi4:14b` for extraction, `deepseek-r1:14b` for reasoning).
* **Embeddings:** `mxbai-embed-large` with native GPU batching.
* **Vector Store:** Qdrant (Local persistent storage).
* **Graph Store:** SQLite3 (Native relational mapping with recursive querying).
* **Validation:** Pydantic (Defensive coercion typing).

---

## 🚦 Quick Start

1.  **Install Dependencies:**
    ```bash
    pip install -r requirements.txt
    ```
2.  **Run Ingestion & Build:**
    ```bash
    python main.py --path ./dataset_local --rebuild --densify
    ```
3.  **Query the Authority:**
    ```bash
    python main.py --query "What is the primary root cause of metastability?"
    ```