# Changelog

All notable changes to the **Knowledge Compiler** project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

# Changelog

All notable changes to the Knowledge Compiler project will be documented in this file.

## [6.3.1] - 2026-04-28
### Fixed
- **Telemetry Crash:** Resolved `AttributeError: 'SQLiteGraphStore' object has no attribute 'get_file_hash'` by restoring file-tracking methods in `graph/sqlite_store.py`.
- **Pipeline Orchestration:** Restored full CLI argument support (`--workers`, `--ctx`) and multi-phase file routing (Glossary vs. Dataset) in `main.py` that were temporarily omitted during the v6.3 signature alignment.

## [6.3.0] - 2026-04-28
### Added
- **Source-Normalized Consensus:** `Densify` pass now uses a logarithmic weighting formula (`Confidence * (1.0 + ln(unique_sources))`) to mathematically protect edges that possess multi-document agreement from being pruned.
- **Deterministic Edge Hashing:** Replaced incremental edge IDs with MD5 hashes (`source_relation_target`) in `pipeline/compile.py` to elegantly merge duplicate LLM extractions and completely eliminate SQLite `UNIQUE constraint failed` crashes during large-batch runs.
- **Hybrid JSON Injection:** Proven support for dropping pre-compiled, human-verified JSON datasets directly into the pipeline to create indestructible, high-consensus anchor points (e.g., TMR and Soft Errors).

### Changed
- **Defensive Schema Validation:** Upgraded `ir/schema.py` to use Pydantic `BeforeValidator` and a custom `CoercedStr` alias. This automatically sanitizes LLM extraction hallucinations (like outputting a list of strings instead of a single string) without crashing the pipeline.
- **Consensus-Aware Reasoner:** The `ReasoningEngine` now extracts and formats `source_files` metadata, explicitly outputting "Citation Counts" and "High Consensus" flags in the context block provided to the reasoning LLM.
- **Database Schema Expansion:** Added the `source_files` column to the `edges` table in `graph/sqlite_store.py` to track the origin of every merged relationship.

## [6.2.0] - 2026-04-28
### Changed
- **Schema Unlock (Cross-Layer Physics):** Emptied the `rank_constraints` array in `domain_schema.json`. This correctly allows physical-layer events (e.g., Ionizing Radiation) to cause logic-layer events (e.g., Soft Errors) without being blocked by the Ontology Gatekeeper.
- **Prompt Synchronization:** Updated the `causal_laws` array in `domain_prompts.json` to explicitly allow "violations of properties" (like Setup and Hold times) to act as causal agents, aligning the LLM's extraction rules with the relaxed ontology schema.
- **Safe Negative Constraints:** Added specific negative constraints to `domain_schema.json` to prevent logical impossibilities, such as "a failure fixing another failure."

## [5.4.0] - 2026-04-28
### 🚀 Modular Domain Upgrade: Cross-Engineering Portability
*This release decouples the compiler logic from hardcoded hardware physics, allowing the engine to synthesize knowledge for any technical domain (e.g., Aerospace, Software, Finance) via external schema configuration.*

### Added
- **External Domain Schemas:** Implemented `domain_schema.json` to define "Laws of the Land" (Layers, Allowed Verbs, and Negative Constraints) outside of the Python source code.
- **Universal Node Parity:** Added `domain` and `sub_type` fields to all Pydantic models (`Concept`, `Pattern`, `Failure`) to ensure consistent provenance tracking and validation.
- **Natural Language Synthesis:** Restored the LLM's ability to provide detailed engineering advice by disabling forced JSON mode during the final reasoning stage (resolving the "Reasoning Paradox").
- **Enhanced Telemetry:** Restored `Ctx` percentage tracking in the CLI by updating `KnowledgeCompiler` return paths, allowing real-time context window profiling.

### Changed
- **Decoupled Architecture:** Removed hardcoded `KnowledgeLayer` and `RelationType` Enums. The system now utilizes dynamic string-based validation, resolving multiple `ImportError` blocks in the pipeline.
- **Relational-First Sync:** Hardened the commit sequence to persist data to SQLite *before* updating the Qdrant vector store, eliminating race conditions where concurrent workers failed to find metadata during semantic merging.
- **High-Performance Embedding Batching:** Upgraded the vector layer to utilize the modern Ollama `/api/embed` endpoint, enabling native GPU array processing and eliminating the sequential HTTP loop bottleneck.

### Fixed
- **The "Whitespace Trap":** Patched a critical `400 Bad Request` bug in the Ollama API by using a literal period `"."` to prevent the trimmer from sending empty strings to the embedding model.
- **Hardware-Safe Chunking:** Updated the `SemanticChunker` regex to safely handle decimals (e.g., `1.2 V.`) and Markdown newlines, preventing glossary terms from blowing out the LLM context window.
- **Pydantic/Dict Type Bridging:** Resolved "argument after ** must be a mapping" errors by implementing safe `model_dump()` checks for LLM-extracted batches.

---

## [5.1.0] - 2026-04-27
### 🚀 Major Release: The Enterprise Scale Neuro-Symbolic Engine
*This release transitions the system from a "smart vector RAG" prototype into a Physics-Aware, Probabilistic Knowledge Graph capable of resolving architectural contradictions and enforcing strict causal hierarchy.*

### Added
- **Layered Causal Hierarchy:** Introduced the `KnowledgeLayer` enum (`physics`, `timing`, `architecture`, `logic_rtl`, `tooling`) in `ir/schema.py`. Abstract artifacts (like Synthesis Latches) are now mathematically forbidden from "causing" fundamental physics (like Metastability).
- **Contextual Edge Scopes:** Relationships now support a `context_scope` field, allowing rules to be architecture-specific (e.g., Clock Gating is tagged as an anti-pattern for `[FPGA Fabric]` but an optimization for `[Mobile ASIC]`).
- **Intent-Aware Traversal (Directional BFS):** The `ReasoningEngine` now extracts user intent (`backward` for root causes, `forward` for effects) to restrict database traversal, preventing the engine from searching irrelevant downstream paths.
- **Precision Entry Points:** Replaced raw-query vector searches with LLM-driven Entity Extraction. The system now searches Qdrant using strict technical entities, curing the "CDC Bias" where broad questions always anchored to the most heavily connected nodes.
- **Cycle Detection & Weight Decay:** Added a `visited_nodes` set and hop-based decay multiplier (`0.85^depth`) to `SQLiteGraphStore.get_decayed_subgraph()`, capping traversal depth to 3 hops and eliminating infinite loops and 48-second timeout bugs.
- **Canonical Deduplication Engine:** Added `graph/canonicalizer.py` to handle Hard Deduplication. Fragmented entities (e.g., `cdc` and `clock_domain_crossing`) are now merged under a single `canonical_id`, gracefully unioning their aliases, descriptions, and significance weights.
- **Automated Graph Pruning:** Added `_prune_weak_edges` to the `--densify` compiler pass to sweep the SQLite database and delete isolated, zero-citation LLM hallucinations.
- **Enterprise UI Tracing:** The Streamlit `web_ui.py` now features a collapsible "System Auditing Trace" showing active causal pathways, traversal intent, and extracted core concepts.

### Changed
- **Reasoner Architecture:** The `ReasoningEngine` was refactored from a path-walking searcher into a high-level orchestrator. Graph-theory math and BFS traversal have been strictly delegated to the `SQLiteGraphStore`.
- **Ontology Validator:** Upgraded from a simple type-checker to a constraint-based physics engine featuring a `banned_causality` list (hard-coded protections against known LLM hallucinations like BRAM -> solves -> metastability).
- **Semantic Black Hole Protection:** Locked the `ConceptResolver` threshold to `>=0.90` to prevent aggressive over-merging during raw text ingestion.

### Fixed
- **Root Cause Misattribution:** Fixed a critical causal leak where "Clock Domain Crossing" (a system condition) was being treated as the fundamental physical cause of "Metastability", overshadowing Setup/Hold Time violations.
- **Sequential Pipeline Flattening:** Fixed an issue where sequential hardware pipelines (e.g., Mechanical Switch -> Debounce -> Synchronizer) were being stored as parallel alternatives.
- **AXI Handshake Misconception:** Corrected the graph logic to accurately reflect that the AXI handshake (`VALID`/`READY`) is a synchronous protocol that does *not* prevent metastability across asynchronous boundaries without dedicated clock converters.

---

## [4.9.0] - 2026-04-24
### Added
- **Interactive Provenance Overlays:** Added click-event listeners to the PyVis network graph in `web_ui.py`. Clicking a probabilistic edge now opens a UI matrix detailing Base Weight, Total Citations, and the Source Node Origins.

---

## [4.8.0] - 2026-04-23
### Added
- **Direct Ingestion Bypass:** Implemented a new pipeline feature allowing pre-extracted Cloud LLM JSON datasets (e.g., from ChatGPT, Claude, DeepSeek) to bypass the local chunking/extraction phases and inject directly into the SQLite compiler.
- **SQLite Damped Accumulation:** Introduced the mathematical formula for consensus weighting: `Weight = Weight + (Confidence * 0.2)` when multiple LLM sources agree on a specific causal edge.