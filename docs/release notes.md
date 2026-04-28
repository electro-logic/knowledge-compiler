# 🚀 Release Notes: Knowledge Compiler v6.6 (The "Grounded Authority" Update)

**Release Date:** April 28, 2026
**Theme:** Moving from *Retrieval* to *Arbitration*.

Version 6.6 addresses the "Semantic Authority Crisis" identified in previous iterations. While v6.3 successfully built a highly dense, consensus-backed knowledge graph, the reasoning layer was behaving like a standard RAG assistant—smoothing over contradictions and occasionally falling victim to "Consensus Gravity."

This release introduces mathematically enforced ontology laws, intent-aware traversal, and strict white-box traceability to ensure the engine acts as an authoritative, physics-bound engineering compiler.

## 🌟 Major Features & Breakthroughs

### 1. The Law of Layers (Physics-First Hierarchy)
* **The Problem:** The system previously allowed architectural patterns (like Clock Domain Crossing) to be cited as the "root cause" of physical phenomena (like Metastability), violating the laws of digital logic.
* **The Fix:** Implemented a strict integer-ranked hierarchy in `domain_schema.json` (`Physics=0`, `Timing=1`, `Architecture=2`, `RTL=3`). 
* **The Mechanism:** When a user asks for a "Root Cause," the `reasoner.py` graph walk is now mathematically forbidden from stopping at any node with a rank higher than `1`. Architecture can no longer "cause" Physics.

### 2. Intent-Aware Functional Filtering (The "Scalpel")
* **The Problem:** "Consensus Gravity." High-citation nodes (like *Synchronous Reset*) were "pulling" the Reasoner into recommending them for unrelated issues (like *Clock Gating* / Power optimization).
* **The Fix:** Added `functional_role` tagging (e.g., `power`, `reset`, `timing`) to the schema and extraction prompts.
* **The Mechanism:** The Reasoner now performs an LLM-based intent analysis before the graph walk. If the user asks about a `power` issue, the vector retriever mathematically penalizes (`score * 0.1`) any neighbors strictly tagged for `reset`, forcing the engine to select the functionally correct **Clock Enable** pattern.

### 3. White-Box Traceability (The Provenance Matrix)
* **The Problem:** To improve natural language fluency, previous versions stripped out explicit `[node_id]` citations, turning the tool into an un-auditable "opinionated chatbot."
* **The Fix:** Replaced the invisible prompt context with a strict **Markdown Evidence Matrix**.
* **The Mechanism:** The Reasoner now generates a tabular audit trail containing the Source Node, Target Node, Consensus Weight, Citation Count, and Context Scope. The synthesis LLM is strictly instructed to append this "Provenance Trace" to the bottom of every answer.

### 4. Domain Affinity Gates
* **The Problem:** Irrelevant domains were occasionally bleeding into specialized queries (e.g., mechanical switch "debouncing" appearing in aerospace "ionizing radiation" mitigations).
* **The Fix:** Added active domain pruning to `_enforce_ontology_laws`. Nodes from incompatible domains (like `mechanical_logic`) are now dropped from aerospace queries unless a specific, high-confidence edge (`>0.95`) explicitly bridges them.

---

## 🛠️ Technical & Architectural Updates

* **Defensive Schema Upgrades (`ir/schema.py`):** * Added `layer` (as a strict Pydantic `Literal`) and `functional_role` to `BaseNode` to reject LLM metadata hallucinations before they reach the database.
  * Synchronized the `IRBatch` and `RelationEdge` class naming to prevent extraction pipeline crashes.
  * Added `metadata` catch-all for LLM usage telemetry.
* **Database Expansion (`graph/sqlite_store.py`):** * Expanded the `nodes` table schema to natively persist `name`, `layer`, `functional_role`, and `domain` for rapid SQL querying.
* **Ontology Gatekeeper Patch (`graph/ontology_validator.py`):** * Fixed a fatal pipeline crash bug by upgrading the validator to safely parse the new nested JSON object format for schema layers.
* **Semantic Canonicalizer (`graph/canonicalizer.py`):** * Instructed the node-merging algorithm to preserve `layer` and `functional_role` tags when consolidating overlapping multi-document extractions.
* **Prompt Evolution (`domain_prompts.json`):** * Rewrote few-shot examples to teach the 14B extraction model how to classify physics layers and functional roles. 
  * Added strict "Arbitration" and "Safety" overrides to the synthesis instructions.

---

### 🔮 What's Next?
With the core graph now operating under strict physical and functional laws, the next phase will focus on **Quantitative Trade-off Calculations**, allowing the Reasoner to mathematically estimate Area/Power/Latency penalties when recommending architectural patterns.