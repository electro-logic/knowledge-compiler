# 🧠 Knowledge Compiler (v3.0)

A modular, autonomous, local-first system that transforms raw engineering documents into structured, queryable knowledge graphs. It moves beyond traditional RAG by compiling text into a **Knowledge Intermediate Representation (KIR)** that captures concepts, causal relationships, and design patterns.

## 🚀 Key Innovations

### ⚡ Parallel Extraction & Pipeline Performance
The ingestion engine utilizes a `ThreadPoolExecutor` to handle multiple document chunks concurrently. On hardware like an **RTX 3060 12GB**, this maximizes GPU throughput and significantly reduces the bottleneck of sequential inference.

### 🛡️ Self-Healing Normalization & Pydantic Shielding
The extraction layer employs aggressive normalization and few-shot prompting to anchor the LLM to a strict schema. It automatically detects and flattens overly-clever LLM outputs (like nested dictionaries) into valid strings, ensuring 100% Pydantic validation success without falling into infinite repair loops.

### 🧠 Causal Logic Gatekeeper
To prevent "LLM Dyslexia" (reversed causality) and logical paradoxes, the compiler actively filters relations before they hit the database. It enforces strict hardware hierarchy rules and checks for depth-2 cyclic loops, ensuring the Reasoning Engine traverses a mathematically sound graph.

### ⛓️ Multi-Hop Reasoning Chains
Unlike standard vector search, the query engine performs BFS-based pathfinding over the graph. By dynamically expanding the vector search radius (`top_k=10`), it effectively bridges isolated knowledge islands, providing a logical "trace" of its reasoning (e.g., *Feature X -> enables -> Requirement Y -> prevents -> Failure Z*).

### 🔄 Incremental Ingestion & Change Detection
A hashing layer computes MD5 signatures for all input files. The system automatically skips already-processed documents and detects modifications, ensuring the knowledge graph evolves without redundant computation.

---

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

---

## 💻 Hardware & Software Requirements

- **GPU**: NVIDIA RTX 3060 12GB (Recommended Baseline) or equivalent.
- **RAM**: 16GB Minimum.
- **Local Runtime**: [Ollama](https://ollama.ai/) must be running locally.
- **Models**: 
  - Extraction: `qwen2.5-coder:7b` (Gold standard for JSON logic) or `llama3.1:8b`.
  - Embeddings: `nomic-embed-text` (Extremely lightweight, prevents VRAM fragmentation).

---

## 🛠️ Operational Guide

### Initial Setup
```bash
pip install -r requirements.txt
```

### Compile Knowledge (Full Pipeline)
To process a primary dataset, using a glossary to establish anchor nodes, and utilizing the optimized model stack:
```bash
python main.py --input ./dataset1 --glossary ./glossary1/0_glossary.md --model qwen2.5-coder:7b --embedding nomic-embed-text --threshold 0.70 --workers 1
```

### Incremental Updates
Run the same command; the system will detect new or changed files and only process the difference.

### Batch Reasoning
To test the graph's logic against a suite of predefined questions, append the `--queries` flag:
```bash
python main.py --input ./dataset1 --queries questions.txt
```

### Interactive Reasoning
Query the graph in a terminal chat loop using the persistent database:
```bash
python main.py --input ./dataset1
```

### Graph Visualization
Generate a searchable, interactive HTML map of your knowledge:
```bash
python viewer.py
```

---

## 🧭 Project Roadmap

- [x] **Phase 1: Foundation** (Parallel Extraction, PDF Ingestion, Profiling).
- [x] **Phase 2: Structure** (Hybrid Store, Multi-Metric Resolution, Normalization).
- [x] **Phase 3: Logic** (Multi-Hop Traversal, Reasoning Paths, Canonicalization).
- [ ] **Phase 4: Optimization** (Batch vector upserts, UI visualization refactoring).
- [ ] **Phase 5: Adapters** (YouTube transcript ingestion, Web-crawling adapters).

---

## 🤝 Philosophy
> **Knowledge is not text. Knowledge is structure.**
> The Knowledge Compiler treats the LLM as a compiler backend for human thought, transforming flat data into a navigable reasoning network.