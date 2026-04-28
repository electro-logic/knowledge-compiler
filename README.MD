# 🧠 Knowledge Compiler (v6.3: Source-Normalized Consensus Engine)

A modular, autonomous, local-first system that transforms raw engineering documents into structured, queryable knowledge graphs. It moves beyond traditional Vector RAG by acting as a **Probabilistic Neuro-Symbolic Consensus Engine**. It compiles text into a Knowledge Intermediate Representation (KIR) that enforces strict domain physics, tracks weighted causal relationships, and mathematically arbitrates industry consensus.

---

## 💡 The "Aha!" Moment: Standard RAG vs. Knowledge Compiler

Imagine you feed your AI an ASIC manual from 2004 and a modern Xilinx FPGA manual from 2024, and then ask: *"Should I use Clock Gating to save power?"*

❌ **Standard RAG (Vector Search):**
> *"Clock gating is an effective way to reduce dynamic power consumption. However, it can also introduce clock skew. You should use it carefully."*
*(Result: Conflicting, non-committal text snippets that mix architectural domains).*

✅ **The Knowledge Compiler (v6.3):**
> *"**Do not use Clock Gating in an FPGA.** While ASIC literature recommends it for power optimization [Context: Mobile ASIC], gating the physical clock tree in an FPGA causes severe clock skew and metastability [Context: FPGA Fabric]. You should implement a synchronous **Clock Enable** pattern instead."*
*(Result: Context-aware arbitration, backed by a weighted causal path and strict domain laws).*

---

## 🚀 Core Architecture (The v6.3 Pillars)

### 1. Modular Truth (Domain Schemas)
The engine is no longer hardcoded for hardware. It uses a `domain_schema.json` to define the "Laws of the Land."
* **Layered Causal Hierarchy:** Define layers (e.g., `Physics` → `Architecture`) where high-level abstractions are mathematically forbidden from "causing" fundamental phenomena, while allowing cross-layer physical events (e.g., Radiation causing Soft Errors).
* **Negative Constraints:** Define global restrictions (e.g., "Failures cannot fix other Failures").
* **Verb Permissions:** Restrict specific relationship types between node categories (e.g., `Pattern` can `fix` a `Failure`, but a `Failure` cannot `implements` a `Concept`).

### 2. Source-Normalized Consensus (New in v6.3)
The graph survives hallucination pruning by requiring multi-source agreement.
* **Logarithmic Weighting:** Edge weights are mathematically boosted based on the number of unique documents corroborating a claim: `Confidence * (1.0 + ln(unique_sources))`.
* **Deterministic Edge Hashing:** Relationships are converted to MD5 hashes (`source_relation_target`) to prevent database collisions and elegantly merge overlapping LLM extractions.
* **Hybrid Injection:** Support for bypassing the LLM extraction phase entirely to inject pre-compiled, human-verified JSON datasets directly into the consensus graph.

### 3. Traversal Intelligence (The Reasoner)
The Reasoner orchestrates **Intent-Aware Directional BFS** over the SQLite graph.
* **Precision Entry Points:** The LLM extracts exact core entities from the prompt to anchor the search, preventing highly connected "super-nodes" from dominating retrieval.
* **Directional Walks:** The system analyzes query intent to walk **backward** for root causes or **forward** for effects and mitigations.
* **Decaying Relevance:** A hop-based decay multiplier (`0.85^depth`) prunes noisy tangential paths during multi-hop reasoning.

### 4. High-Performance Vector & Defensive Schema
* **GPU Batching:** Upgrades to Ollama’s `/api/embed` endpoint allow for native array processing, eliminating sequential HTTP bottlenecks.
* **Defensive Pydantic Schema:** The `IRBatch` pipeline uses `BeforeValidator` and `CoercedStr` to gracefully handle LLM formatting hallucinations (e.g., list-to-string coercion) without crashing.
* **Hardware-Safe Chunking:** The `SemanticChunker` uses specialized regex to handle decimals (e.g., `1.2 V.`) and Markdown technical layouts without shattering context.

---

## ⚙️ The Pipeline Flow

1.  **Ingestion:** `PDFLoader` (IBM Docling) / `MarkdownLoader` extracts text and layouts.
2.  **Semantic Chunking:** `SemanticChunker` groups sentences by centroid-based topic drift.
3.  **Extraction:** LLM generates structured `IRBatch` (JSON) using externalized `domain_prompts.json` guidelines.
4.  **Consensus Merging:** Edges are hashed deterministically; multi-source agreement increases relationship survival rates against the densification pruner.
5.  **Ontology Gatekeeper:** Edges are validated against `domain_schema.json` to drop impossible causality.
6.  **Reasoning:** User queries trigger a decaying graph walk to synthesize a physics-compliant, natural language response.

---

## 🛠️ Tech Stack
* **LLM Backend:** Ollama (Default: `phi4:14b` for extraction, `deepseek-r1:14b` for reasoning).
* **Embeddings:** `mxbai-embed-large` via Ollama GPU batching.
* **Vector Store:** Qdrant (Local persistent storage).
* **Graph Store:** SQLite3 (Native relational edge mapping with recursive querying).
* **Validation:** Pydantic (Defensive coercion typing).

---

## 🚦 Quick Start

1.  **Install Dependencies:**
    ```bash
    pip install -r requirements.txt
    ```
2.  **Ensure Ollama is running** with your chosen models.
3.  **Define your Domain:** Create or edit `domain_schema.json` and `domain_prompts.json` in your root folder.
4.  **Compile and Build:**
    ```bash
    python main.py --path ./dataset_local --rebuild --densify
    ```
5.  **Query the Graph:**
    ```bash
    python main.py --query "What is the root cause of metastability?"
    ```