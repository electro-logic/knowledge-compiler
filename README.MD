# 🧠 Knowledge Compiler (v4.6)

A modular, autonomous, local-first system that transforms raw engineering documents into structured, queryable knowledge graphs. It moves beyond traditional RAG by acting as a **Probabilistic Neuro-Symbolic Consensus Engine**, compiling text into a Knowledge Intermediate Representation (KIR) that captures concepts, weighted causal relationships, and industry consensus.



---

## 💡 The "Aha!" Moment: Standard RAG vs. Knowledge Compiler

Imagine you feed your AI an ASIC manual from 2004 and a modern Xilinx FPGA manual from 2024, and then ask: *"Should I use Clock Gating to save power?"*

❌ **Standard RAG (Vector Search):**
> *"Clock gating is an effective way to reduce dynamic power consumption. However, it can also introduce clock skew. You should use it carefully."*
*(Result: Conflicting, non-committal text snippets).*

✅ **The Knowledge Compiler (v4.6):**
> *"**Do not use Clock Gating in an FPGA.** While ASIC literature recommends it (Consensus Weight: 1.15), modern FPGA literature explicitly warns that it violates rigid clock tree physics (Consensus Weight: 2.30). For your architecture, the recommended pattern is using **Clock Enables**."*
*(Result: A mathematically arbitrated engineering decision with traceable reasoning).*

---

## 🌟 Core Differentiators

### ⚖️ Weighted Neural Consensus
Unlike traditional RAG, this engine calculates a **Consensus Weight** for every relationship. Using a **Damped Accumulation** model, the system mathematically favors engineering facts that appear across multiple independent sources.

### 🛡️ Causal Logic Gatekeeper (The Physics Engine)
The system enforces the **Fundamental Law of Causality** through a strict ontology matrix. It actively rejects "hallucinated physics," such as static properties (e.g., Setup Time) being cited as causal agents, and automatically repairs inverted LLM logic.

### 🔍 White-Box Traceability
Every causal link in the graph includes an explicit **Reasoning** field. This allows engineers to audit the "Neural Arbitration" behind any recommendation, seeing the specific logic used by the LLM to establish a connection.

### 🚀 Layout-Aware Ingestion
Utilizing **IBM Docling**, the compiler performs high-fidelity extraction of multi-column PDFs, Markdown tables, and technical schematics. Schematics are automatically Rip-and-Saved to a local assets folder for manual architectural review.

---

## 🏗️ Technical Architecture

### 📂 1. Advanced Ingestion
- **Docling PDF Loader**: Vision-based layout parsing and schematic asset extraction.
- **Semantic Cosine Chunker**: Uses sentence-vector similarity to group "atomic ideas," preventing context fractures at chunk boundaries.

### 🔍 2. Knowledge Extraction (KIR v4.6)
Each chunk is mapped to a structured **IRBatch** containing:
- **ConceptNodes**: Definitions with importance scoring and domain tagging.
- **PatternNodes**: Verified solutions with explicit tradeoffs.
- **FailureNodes**: Symptoms, root causes, and fixes.
- **Probabilistic Relations**: Edges with confidence, weight, and reasoning.

### ⚖️ 3. Probabilistic Persistence
- **SQLite Graph Store**: Atomic bulk transactions for adjacency lists and weighted consensus math.
- **Qdrant Vector Store**: Persistent high-dimensional indexing with **Consensus Boosting** to prioritize authoritative sources.

---

## 💻 System Requirements & Telemetry
- **Hardware**: NVIDIA RTX 3060 12GB+ or Mac M-Series (16GB RAM Minimum).
- **Telemetry**: The CLI provides a real-time **Ctx: X%** health indicator, monitoring LLM context window saturation to prevent data loss.
- **Models**: `phi4:14b` (Extraction), `deepseek-r1:14b` (Reasoning), `nomic-embed-text` (Embeddings).

---

## 📜 License
Released under a **Strict Non-Commercial and Research-Only License**. The Knowledge Compiler is intended exclusively for academic exploration and non-profit research purposes.