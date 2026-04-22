# 🧠 Knowledge Compiler — Project Notes



This document tracks design decisions, architecture, and future directions of the Knowledge Compiler system.



---



# 🎯 Vision



The goal of this project is to transform raw documents into a **structured, queryable knowledge graph IR**.



Instead of traditional RAG systems that retrieve text chunks, we compile knowledge into:



- Concepts

- Patterns

- Failure modes

- Evidence-backed relationships



This enables:

> multi-hop reasoning over structured knowledge instead of text retrieval.



---



# 🧠 Key Idea



We treat an LLM as a **compiler backend**, not a chatbot.



Pipeline:





Raw Documents

↓

Chunking

↓

LLM Extraction (IRBatch)

↓

Knowledge IR Graph

↓

Vector + Graph Stores

↓

Reasoning Engine





---



# 🆚 Comparison: LLM Wiki vs Knowledge Compiler



## LLM Wiki

- Converts documents into readable wiki pages

- Focus on summarization

- Human-centric navigation

- Weak structural consistency



## Knowledge Compiler

- Converts documents into structured IR graphs

- Focus on reasoning and retrieval

- Machine + human hybrid system

- Strong structure + traceability



Key difference:

> Wiki = presentation layer  

> Compiler = representation layer



---



# 🧱 Current Architecture



## Core Components



### 1. IR Schema

Defines structured knowledge types:

- ConceptNode

- PatternNode

- FailureNode

- EvidenceNode

- RelationEdge



---



### 2. LLM Extraction Layer

Responsible for converting raw text into IRBatch objects.



Key properties:

- strict JSON output

- schema validation

- repair loop for malformed outputs



---



### 3. Graph Store

Stores relationships between knowledge nodes.



Features:

- adjacency list structure

- forward + backward traversal

- multi-hop reasoning support



---



### 4. Vector Store

Provides semantic search over nodes.



Features:

- embedding-based retrieval

- hybrid graph expansion

- supports fuzzy queries



---



### 5. Compiler Pipeline

Orchestrates full system:



- chunk → extract → validate → store → query



---



# 🔥 Key Design Principles



## 1. Knowledge is structured, not textual

We do not store documents as primary artifacts.



## 2. Evidence is mandatory

Every fact must link back to source text.



## 3. Graph-first reasoning

Relationships are first-class citizens.



## 4. Hybrid retrieval

Vector similarity + graph traversal = reasoning system.



---



# 🧠 IR Philosophy



The Knowledge IR is designed like a compiler IR:



- stable intermediate representation

- optimized for transformation

- independent of input format

- reusable across domains



---



# 🧪 Current MVP Status



Implemented:



✔ IR schema (Pydantic)  

✔ LLM abstraction layer  

✔ Extraction pipeline  

✔ Graph store (in-memory)  

✔ Vector store (simple cosine search)  

✔ End-to-end compiler pipeline  

✔ CLI entry point  



---



# ⚠️ Current Limitations



## 1. Chunking is naive

- fixed-size splitting

- no semantic structure awareness



## 2. Embeddings are placeholder

- Dummy embedding model currently used in tests



## 3. No deduplication layer

- duplicate concepts may exist



## 4. No canonicalization

- multiple representations of same idea not merged



## 5. No persistent storage

- everything is in-memory only



---



# 🚀 Next Steps (Roadmap)



## Phase 1 — Quality Improvements (HIGH PRIORITY)



### 1. Semantic Chunking

- structure-aware splitting (headings, code blocks)

- reduce context loss



### 2. Real Embedding Model

- integrate `bge-small` or `sentence-transformers`

- replace dummy embeddings



---



## Phase 2 — Knowledge Quality Layer



### 3. Deduplication Engine

- merge duplicate concepts

- similarity clustering



### 4. Concept Canonicalization

- unify alternative definitions

- maintain multiple viewpoints



---



## Phase 3 — Storage Upgrade



### 5. Persistent Graph Store

- SQLite or Neo4j backend

- graph persistence across runs



### 6. Vector DB Upgrade

- Qdrant or FAISS integration



---



## Phase 4 — Intelligence Layer



### 7. Multi-hop reasoning engine

- graph traversal reasoning

- explanation generation



### 8. Failure-first knowledge indexing

- prioritize debugging knowledge



---



## Phase 5 — Productization



### 9. Plugin system

- ingestion plugins

- model backends

- storage backends



### 10. CLI + Web UI

- query interface

- graph visualization



---



# 💡 Long-term Vision



This system aims to become:



> a universal compiler for knowledge across domains



Not just a search tool, but a system that:

- structures knowledge

- preserves reasoning paths

- enables debugging of information itself



---



# 📌 Current Focus



Primary focus right now:



> Improve ingestion quality (chunking + embeddings)



Because:

- IR is already defined

- pipeline works

- next bottleneck is input quality



---



# 🧭 Guiding Principle



> If information is not structured, it cannot be reasoned about.

