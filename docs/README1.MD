# 🧠 Knowledge Compiler (v3.0)

A modular, local-first system that transforms raw engineering documents into structured, queryable knowledge graphs. It moves beyond traditional RAG by compiling text into a **Knowledge Intermediate Representation (KIR)** that captures concepts, causal relationships, and design patterns.

## 🚀 Key Innovations

### ⚡ Parallel Extraction & Pipeline Performance
The ingestion engine utilizes a `ThreadPoolExecutor` to handle multiple document chunks concurrently. On hardware like an **RTX 3060 12GB**, this maximizes GPU throughput and significantly reduces the bottleneck of sequential inference.

### 🔄 Incremental Ingestion & Change Detection
A hashing layer computes MD5 signatures for all input files. The system automatically skips already-processed documents and detects modifications, ensuring the knowledge graph evolves without redundant computation.

### 🛡️ Self-Healing Normalization
The extraction layer employs aggressive normalization and few-shot prompting to anchor the LLM to a strict schema. It automatically corrects common hallucinations—such as invalid relation types or missing fields—before they reach the storage layer.

### ⛓️ Multi-Hop Reasoning Chains
Unlike standard vector search, the query engine performs BFS-based pathfinding over the graph. It can explain complex relationships like *Feature X -> enables -> Requirement Y -> prevents -> Failure Z*, providing a logical "trace" of its reasoning.

---

## 🏗️ Technical Architecture

### 📂 1. Ingestion Layer
- **PDF Loader**: High-fidelity text extraction with metadata preservation.
- **Semantic Chunker**: Breaks text into "atomic ideas" (approx. 1500 chars) instead of arbitrary token counts.

### 🔍 2. Knowledge Extraction
Each chunk is mapped to a structured **IRBatch** containing:
- **ConceptNodes**: Definitions and domains.
- **PatternNodes**: Problems and verified solutions.
- **FailureNodes**: Symptoms, root causes, and fixes.
- **EvidenceNodes**: Direct links to the source text.

### ⚖️ 3. Canonicalization & Deduplication
A multi-metric resolver identifies equivalent concepts across documents using:
- **Semantic Similarity**: Vector-based meaning.
- **Lexical Overlap**: Jaccard similarity of names.
- **Domain Guardrails**: Prevents accidental merging of distinct technical fields.

### 🗄️ 4. Hybrid Storage Store
- **SQLite**: Persistence for the adjacency list (edges), node metadata, and file processing records.
- **Qdrant**: High-dimensional indexing for semantic retrieval and entity resolution.

---

## 💻 Hardware & Software Requirements

- **GPU**: NVIDIA RTX 3060 12GB (Recommended Baseline) or equivalent.
- **RAM**: 16GB Minimum.
- **Local Runtime**: [Ollama](https://ollama.ai/) must be running locally.
- **Models**: 
  - Extraction: `mistral-nemo:12b` or `llama3.1:8b`.
  - Embeddings: `BAAI/bge-large-en-v1.5` (automatically managed).

---

## 🛠️ Operational Guide

### Initial Setup
```bash
pip install -r requirements.txt
```

### Compile Knowledge
To process a directory of documents:
```bash
python main.py --input ./dataset --model mistral-nemo:12b
```

### Incremental Updates
Run the same command; the system will detect new or changed files and only process the difference.

### Interactive Reasoning
Query the graph using the persistent database:
```bash
python main.py --input ./dataset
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
- [ ] **Phase 4: Optimization** (Batch vector upserts, Set-based LLM decoding).
- [ ] **Phase 5: Adapters** (YouTube transcript ingestion, Web-crawling adapters).

---

## 🤝 Philosophy
> **Knowledge is not text. Knowledge is structure.**
The Knowledge Compiler treats the LLM as a compiler backend for human thought, transforming flat data into a navigable reasoning network.