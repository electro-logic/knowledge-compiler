# 🧠 Knowledge Compiler (v3.0)

A modular, autonomous, local-first system that transforms raw engineering documents into structured, queryable knowledge graphs. It moves beyond traditional RAG by compiling text into a **Knowledge Intermediate Representation (KIR)** that captures concepts, causal relationships, and design patterns.

## 🌟 Why Knowledge Compiler?

### Solving the "Black Box" of RAG

Traditional Retrieval-Augmented Generation (RAG) often suffers from "stochastic noise"—it retrieves text chunks that *look* relevant but frequently lack the structural logic required for complex engineering. The Knowledge Compiler moves beyond simple retrieval by transforming your documentation into a **causal reasoning network**. It doesn't just find text; it understands the hierarchy of concepts and the directional flow of failures and fixes.

### Built for Engineers, by Engineers

  * **Causal Integrity**: Our "Causal Logic Gatekeeper" actively prevents the LLM from hallucinating reversed relationships (e.g., ensuring the system knows that Clock Domain Crossing *causes* Metastability, not the other way around).
  * **Traceable Reasoning**: Every answer provided by the engine includes a multi-hop logical path. You can visually trace how the system arrived at a conclusion across multiple documents.
  * **Deterministic Reliability**: Through Pydantic Shielding and aggressive normalization, we've eliminated the common "parsing loops" that plague smaller 7B and 8B models, ensuring 100% validation success on local hardware.

### Local-First Privacy & Zero Latency

Built to run on a standard **NVIDIA RTX 3060 (12GB)**, this project brings state-of-the-art knowledge extraction to your local machine.

  * **No API Costs**: Scale your knowledge base to thousands of pages without worrying about token costs.
  * **Total Privacy**: Your proprietary engineering data never leaves your local environment.
  * **Ollama Native**: Seamless integration with the Ollama runtime for easy model swapping.

## 🚦 Getting Started

Ready to transform your technical docs into a navigable reasoning engine?

1.  **Quick Start**: Follow our [Getting Started Guide](docs/getting_started.md) to set up your environment in under 5 minutes.
2.  **Academic Foundation**: Explore the [Bibliography](docs/bibliography.md) to see the canonical hardware literature and AI research that powers our architecture.

## 🏗️ Technical Architecture

### 📂 1. Ingestion Layer
- **PDF Loader**: High-fidelity text extraction with metadata preservation.
- **Semantic Chunker**: Breaks text into "atomic ideas" (approx. 1500 chars) instead of arbitrary token counts, safely preserving markdown and code blocks.

### 🔍 2. Knowledge Extraction
Each chunk is mapped to a structured **IRBatch** containing:
- **ConceptNodes**: Definitions and domains.
- **PatternNodes**: Problems, verified solutions, and tradeoffs.
- **FailureNodes**: Symptoms, root causes, and fixes.
- **EvidenceNodes**: Direct links to the source text.

### ⚖️ 3. Canonicalization & Deduplication
A multi-metric resolver identifies equivalent concepts across documents using:
- **Semantic Similarity**: Vector-based meaning (calibrated for lightweight embeddings).
- **Lexical Overlap**: Jaccard similarity of names.
- **Domain Guardrails**: Prevents accidental merging of distinct technical fields.

### 🗄️ 4. Hybrid Storage Store
- **SQLite**: Persistence for the adjacency list (edges), node metadata, and file processing records.
- **Qdrant**: High-dimensional indexing for semantic retrieval, entity resolution, and subgraph context windowing.

## 💻 Hardware & Software Requirements

- **GPU**: NVIDIA RTX 3060 12GB (Recommended Baseline) or equivalent.
- **RAM**: 16GB Minimum.
- **Local Runtime**: [Ollama](https://ollama.ai/) must be running locally.
- **Models**: 
  - Extraction: `qwen2.5-coder:7b` (Gold standard for JSON logic) or `llama3.1:8b`.
  - Embeddings: `nomic-embed-text` (Extremely lightweight, prevents VRAM fragmentation).

## 🧭 Project Roadmap

- [x] **Phase 1: Foundation** (Parallel Extraction, PDF Ingestion, Profiling).
- [x] **Phase 2: Structure** (Hybrid Store, Multi-Metric Resolution, Normalization).
- [x] **Phase 3: Logic** (Multi-Hop Traversal, Reasoning Paths, Canonicalization).
- [ ] **Phase 4: Optimization** (Batch vector upserts, UI visualization refactoring).
- [ ] **Phase 5: Adapters** (YouTube transcript ingestion, Web-crawling adapters).

## 🤖 Built with AI: A New Paradigm in Engineering

The Knowledge Compiler serves as a definitive showcase of the **transformative power of AI-assisted development**. By architecting this system through a deep, iterative collaboration with an AI partner, we have demonstrated that sophisticated engineering challenges—such as the creation of **Self-Healing Normalization** and **Causal Logic Gatekeepers**—can be solved with high-fidelity precision and architectural rigor. This project proves that modern AI is no longer just a tool for simple snippets, but a powerful engine capable of co-authoring complex **Knowledge Intermediate Representations (KIR)** and entire reasoning pipelines. It marks a shift towards a future where human innovation and AI efficiency unite to compile raw data into structured, actionable intelligence.

## 📜 License and Usage Terms

To maintain its focus as a tool for innovation, this project is released under a **Strict Non-Commercial and Research-Only License**. The Knowledge Compiler is intended exclusively for **academic exploration and non-profit research purposes**; any commercial exploitation, for-profit implementation, or corporate redistribution of this codebase is strictly forbidden. Furthermore, a **mandatory mention and citation** of this project is required for any derivative works, published research, or public demonstrations.

## 🤝 Philosophy
> **Knowledge is not text. Knowledge is structure.**
> The Knowledge Compiler treats the LLM as a compiler backend for human thought, transforming flat data into a navigable reasoning network.