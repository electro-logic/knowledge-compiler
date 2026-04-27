# 🧠 Knowledge Compiler (v4.0)

A modular, autonomous, local-first system that transforms raw engineering documents into structured, queryable knowledge graphs. It moves beyond traditional RAG by acting as a **Probabilistic Neuro-Symbolic Consensus Engine**, compiling text into a Knowledge Intermediate Representation (KIR) that captures concepts, causal relationships, and mathematically weighted industry consensus.

---

## 💡 The "Aha!" Moment: Standard RAG vs. Knowledge Compiler

Imagine you feed your AI an ASIC manual from 2004 and a modern Xilinx FPGA manual from 2024, and then ask: *"Should I use Clock Gating to save power?"*

❌ **Standard RAG (Vector Search):**
> *"Clock gating is an effective way to reduce dynamic power consumption in your designs. However, clock gating can also introduce clock skew and glitches. You should use it carefully."*
*(Result: Conflicting, non-committal text snippets that leave the engineer guessing).*

✅ **The Knowledge Compiler (Probabilistic Graph):**
> *"**Do not use Clock Gating in an FPGA.** While the ASIC literature recommends it for power reduction (Consensus Weight: 1.0), modern FPGA literature explicitly warns that it causes Metastability and Clock Skew due to rigid clock trees (Consensus Weight: 2.15). For your architecture, the recommended pattern is using **Clock Enables**."* *(Result: A definitive, mathematically arbitrated engineering decision with traceable citations).*

---

## 🎯 Who is this for?

### 👩‍💻 For Coders & Systems Engineers (The Logic Guardrail)
Stop finding architectural flaws during the synthesis or testing phase. The Knowledge Compiler acts as a deterministic physics engine for your codebase. Feed it your specifications, and it will build a causal map. If you attempt a Clock Domain Crossing without a Synchronizer, the graph flags the missing physics immediately. 

### ✍️ For Technical Writers (The Semantic Linter)
Technical documentation suffers from **"Drift"**—engineers update the code, but forget to update the docs. By pointing the Knowledge Compiler at your codebase and your Markdown tutorials, it acts as a **Semantic Linter**. It will highlight a sentence in your docs and warn you: *"Error: Your documentation states this bus is synchronous, but the graph shows it crosses an asynchronous boundary. This is factually incorrect."*

### 🎓 For Learners & Researchers (The Visual Tutor)
Stop blindly trusting LLM hallucinations. The Knowledge Compiler forces the AI to "show its work." Every answer is accompanied by a visual, multi-hop causal chain. You don't just learn *what* the answer is; you visually explore *why* it is true, tracking the exact textbook citations that build the consensus.

---

## 🌟 Core Differentiators

### Solving the "Opinion Wars" of RAG
Traditional Retrieval-Augmented Generation (RAG) fails when documents contradict each other. The Knowledge Compiler solves this using a **Probabilistic Knowledge Graph (PKG)**. It tracks citations and calculates neural edge weights, allowing the Reasoner to dynamically arbitrate contradictions based on the mathematical consensus of the literature.

### Built for Engineers, by Engineers
* **Causal Integrity**: Our "Causal Logic Gatekeeper" actively prevents the LLM from hallucinating reversed relationships (e.g., ensuring the system knows that Clock Domain Crossing *causes* Metastability, not the other way around).
* **Traceable Consensus**: Every answer provided by the engine includes a multi-hop logical path with exact confidence weights and citation counts. 
* **Layout-Aware Ingestion**: Utilizing IBM Docling, the compiler reads multi-column PDFs, preserves Markdown tables, and automatically rips architectural schematics to a local assets folder.

### Local-First Privacy & Zero Latency
Built to run on a standard **NVIDIA RTX 3060/4060 (12GB/16GB)**, this project brings state-of-the-art knowledge extraction to your local machine.
* **No API Costs**: Scale your knowledge base without worrying about token costs.
* **Total Privacy**: Your proprietary engineering data and schematics never leave your local environment.

---

## 🚦 Getting Started
1. **Quick Start**: Follow our [Getting Started Guide](docs/getting_started.md) to set up your environment in under 5 minutes.
2. **Academic Foundation**: Explore the [Bibliography](docs/bibliography.md) to see the canonical hardware literature and AI research that powers our architecture.

---

## 🏗️ Technical Architecture

### 📂 1. Ingestion Layer
- **Docling PDF Loader**: High-fidelity text, table, and image extraction.
- **Embedding-Based Semantic Chunker**: Breaks text into "atomic ideas" by calculating cosine similarity between sentence vectors, preventing context loss at chunk boundaries.

### 🔍 2. Knowledge Extraction
Each chunk is mapped to a structured **IRBatch** containing:
- **ConceptNodes**: Definitions and domains.
- **PatternNodes**: Problems, verified solutions, and tradeoffs.
- **FailureNodes**: Symptoms, root causes, and fixes.

### ⚖️ 3. Canonicalization & Densification
A multi-metric resolver identifies equivalent concepts across documents. A secondary **Densification Pass** scours the database for overlapping causal edges, incrementing citation counts and mathematically weighting the consensus.

### 🗄️ 4. Hybrid Storage Store
- **SQLite**: Persistence for the adjacency list (edges), probabilistic weights, and node metadata.
- **Qdrant**: High-dimensional indexing for semantic retrieval and context windowing.

---

## 💻 Hardware & Software Requirements
- **GPU**: NVIDIA RTX 3060 12GB (Recommended Baseline) or equivalent Mac M-Series.
- **Local Runtime**: [Ollama](https://ollama.ai/) must be running locally.
- **Models**: `phi4` (Extraction), `deepseek-r1` (Reasoning), `mxbai-embed-large` (Embeddings).

---

## 📜 License and Usage Terms
Released under a **Strict Non-Commercial and Research-Only License**. The Knowledge Compiler is intended exclusively for academic exploration and non-profit research purposes.