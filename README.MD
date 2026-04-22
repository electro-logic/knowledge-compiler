# 🧠 Knowledge Compiler

A modular, open-source system that transforms raw documents into structured, queryable knowledge graphs using local or remote LLMs.

Instead of traditional RAG (retrieval-augmented generation), this project builds a **Knowledge IR (Intermediate Representation)** that captures:

- Concepts
- Relationships
- Engineering patterns
- Failure modes
- Evidence-linked knowledge graphs

The goal is to move from *document search* → *structured reasoning systems*.

---

# 🚀 Why this project exists

Most RAG systems today:
- retrieve chunks of text
- paste them into prompts
- generate answers

This works, but it:
- loses structure
- misses relationships between ideas
- fails on debugging-heavy domains (engineering, FPGA, systems, etc.)

### Knowledge Compiler idea:
> Convert unstructured knowledge into a **machine-readable reasoning graph**

---

# 🧩 Core idea

We treat an LLM not as a chatbot, but as a **compiler backend**:


Raw Documents

↓

Semantic Chunking

↓

LLM Extraction (structured JSON)

↓

Knowledge IR (Concept Graph)

↓

Vector DB + Graph DB

↓

Reasoning Query Engine


---

# 🏗️ Architecture

## 1. Ingestion Layer
Supports:
- PDF documents
- Markdown files
- Web pages (HTML)
- Code (optional extension)

Pluggable via adapters.

---

## 2. Chunking Layer
Semantic chunking instead of fixed-size splitting:
- preserves headings
- preserves code blocks
- preserves logical sections

Goal: one idea per chunk.

---

## 3. Knowledge Extraction (Core Engine)

Each chunk is processed by an LLM into structured JSON:

### Extracted elements:
- Concepts
- Definitions
- Relationships
- Patterns (if applicable)
- Failure modes / edge cases
- Examples (code, formulas, steps)

This forms the **Knowledge IR (KIR)**.

---

## 4. Canonicalization Layer

- Deduplicates similar concepts
- Merges overlapping definitions
- Preserves multiple viewpoints (important!)

Output:
> a canonical knowledge graph with traceable evidence

---

## 5. Storage Layer

Hybrid system:

- **Vector DB** (semantic retrieval): Qdrant
- **Graph DB** (relationships): Neo4j or lightweight adjacency store
- **Raw evidence store**: original chunks with citations

---

## 6. Query Engine

At query time:
1. Detect intent (concept / debug / design / explanation)
2. Retrieve:
   - vector similarity
   - graph neighbors
3. Rerank and synthesize response
4. Always preserve traceability to source chunks

---

# 🧠 LLM Strategy

We do NOT rely on a single model.

## Primary model (extractor)
- Qwen3.5 9B Instruct (recommended baseline)
- Responsible for structured extraction

## Optional enhancer
- Qwen3.6 or similar models
- Used for refinement, summarization, or graph compression

## Embeddings
- bge-small-en or nomic-embed-text

---

# 🔥 Key Innovations (“Magic Sauce”)

## 1. Knowledge IR (Intermediate Representation)
We explicitly define structured objects:

- ConceptNode
- RelationEdge
- PatternNode
- FailureNode
- EvidenceChunk

This makes knowledge machine-processable.

---

## 2. Failure-first indexing
Instead of only storing definitions, we also store:
- what breaks
- how systems fail
- real-world debugging cases

This is critical for engineering domains.

---

## 3. Multi-view canonicalization
We do NOT discard alternate explanations.

Instead we preserve:
- formal definitions
- intuitive explanations
- engineering interpretations

---

## 4. Graph + Vector hybrid reasoning
We combine:
- semantic retrieval (vector DB)
- structural reasoning (graph traversal)

---

# 🧪 Example use cases

Although initially designed for FPGA knowledge, this system is general-purpose:

- FPGA / digital design knowledge base
- Software engineering documentation
- Robotics systems knowledge
- Scientific literature processing
- Internal company knowledge graphs

---

# 💻 Hardware requirements

Designed to run locally:

### Minimum:
- RTX 3060 12GB (recommended baseline)
- 16GB RAM

### Supported:
- CPU-only (slow but possible)
- GPU accelerated (recommended)

---

# 🛠️ Tech stack (initial)

- Python
- LlamaIndex (optional ingestion layer)
- Qdrant (vector database)
- Neo4j (optional graph DB)
- Ollama / llama.cpp (local LLM runtime)

---

# 🧭 Project roadmap

## Phase 1 — MVP
- PDF ingestion
- chunking system
- LLM extraction → JSON
- vector database storage

---

## Phase 2 — Structure
- concept deduplication
- relationship graph building
- evidence linking

---

## Phase 3 — Intelligence layer
- failure-mode indexing
- pattern detection
- multi-view canonical concepts

---

## Phase 4 — Open-source release
- plugin system:
  - ingestion plugins
  - model backends
  - storage backends
- documentation
- reproducible pipelines

---

# 🤝 Philosophy

This project is built on a simple belief:

> Knowledge is not text. Knowledge is structure.

Documents are just the raw material.

---

# 📌 Status

🚧 Early design phase  
🧠 Architecture being defined  
⚙️ First implementation incoming

---

# 📜 License

MIT (or choose later)