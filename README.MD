# 🧠 Knowledge Compiler (v5.4: Multi-Domain Enterprise)

A modular, autonomous, local-first system that transforms raw engineering documents into structured, queryable knowledge graphs. It moves beyond traditional Vector RAG by acting as a **Probabilistic Neuro-Symbolic Consensus Engine**. It compiles text into a Knowledge Intermediate Representation (KIR) that enforces strict domain physics, tracks weighted causal relationships, and mathematically arbitrates industry consensus.

---

## 💡 The "Aha!" Moment: Standard RAG vs. Knowledge Compiler

Imagine you feed your AI an ASIC manual from 2004 and a modern Xilinx FPGA manual from 2024, and then ask: *"Should I use Clock Gating to save power?"*

❌ **Standard RAG (Vector Search):**
> *"Clock gating is an effective way to reduce dynamic power consumption. However, it can also introduce clock skew. You should use it carefully."*
*(Result: Conflicting, non-committal text snippets that mix architectural domains).*

✅ **The Knowledge Compiler (v5.4):**
> *"**Do not use Clock Gating in an FPGA.** While ASIC literature recommends it for power optimization [Context: Mobile ASIC], gating the physical clock tree in an FPGA causes severe clock skew and metastability [Context: FPGA Fabric]. You should implement a synchronous **Clock Enable** pattern instead."*
*(Result: Context-aware arbitration, backed by a weighted causal path and strict domain laws).*

---

## 🚀 Core Architecture (The v5.4 Pillars)

### 1. Modular Truth (Domain Schemas)
The engine is no longer hardcoded for hardware. It uses a `domain_schema.json` to define the "Laws of the Land."
* **Layered Causal Hierarchy:** Define layers (e.g., `Physics` → `Architecture`) where high-level abstractions are mathematically forbidden from "causing" fundamental phenomena.
* **Negative Constraints:** Define global restrictions (e.g., "Static Components cannot cause Phenomena").
* **Verb Permissions:** Restrict specific relationship types between node categories (e.g., `Pattern` can `fix` a `Failure`, but a `Failure` cannot `implements` a `Concept`).

### 2. Traversal Intelligence (The Reasoner)
The Reasoner orchestrates **Intent-Aware Directional BFS** over the SQLite graph.
* **Precision Entry Points:** The LLM extracts exact core entities from the prompt to anchor the search, preventing highly connected "super-nodes" from dominating retrieval.
* **Directional Walks:** The system analyzes query intent to walk **backward** for root causes or **forward** for effects and mitigations.
* **Decaying Relevance:** A hop-based decay multiplier (`0.85^depth`) prunes noisy tangential paths during multi-hop reasoning.

### 3. Graph Hygiene (The Canonicalizer)
To prevent "Semantic Black Holes" and fragmentation, the graph utilizes a **Canonical Root ID System**.
* **Semantic Resolution:** Fragmented extractions (e.g., `cdc` vs `clock_domain_crossing`) are merged under a single root ID based on vector similarity (>0.90).
* **Consensus Merging:** Descriptions, tradeoffs, and citation counts are intelligently unioned to create hyper-dense, high-importance nodes.

### 4. High-Performance Vector Layer
* **GPU Batching:** Upgraded to Ollama’s `/api/embed` endpoint for native array processing, eliminating sequential HTTP bottlenecks.
* **Hardware-Safe Chunking:** The `SemanticChunker` uses specialized regex to handle decimals (e.g., `1.2 V.`) and Markdown technical layouts without shattering context.

---

## ⚙️ The Pipeline Flow

1.  **Ingestion:** `PDFLoader` (IBM Docling) / `MarkdownLoader` extracts text and layouts.
2.  **Semantic Chunking:** `SemanticChunker` groups sentences by centroid-based topic drift.
3.  **Extraction:** LLM generates structured `IRBatch` (JSON) with probabilistic metadata (confidence, reasoning).
4.  **Canonicalization:** Concepts are deduplicated and merged in the SQLite and Qdrant stores.
5.  **Ontology Gatekeeper:** Edges are validated against the `domain_schema.json` to drop hallucinated causality.
6.  **Reasoning:** User queries trigger a decaying graph walk to synthesize a physics-compliant, natural language response.

---

## 🛠️ Tech Stack
* **LLM Backend:** Ollama (Default: `phi4:14b` for extraction, `deepseek-r1:14b` for reasoning).
* **Embeddings:** `mxbai-embed-large` via Ollama GPU batching.
* **Vector Store:** Qdrant (Local persistent storage).
* **Graph Store:** SQLite3 (Native relational edge mapping with recursive querying).
* **Dashboard:** Streamlit + PyVis (Interactive topological overlays).

---

## 🚦 Quick Start

1.  **Install Dependencies:**
    ```bash
    pip install -r requirements.txt
    ```
2.  **Ensure Ollama is running** with your chosen models.
3.  **Define your Domain:** Create or edit `domain_schema.json` in your dataset folder.
4.  **Compile and Build:**
    ```bash
    python main.py --path ./dataset_local --rebuild --schema ./dataset_local/domain_schema.json
    ```
5.  **Launch the Dashboard:**
    ```bash
    streamlit run web_ui.py
    ```