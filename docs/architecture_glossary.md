### 1. Knowledge Representation
* **Knowledge Intermediate Representation (KIR) v4.6**: The internal structured schema used to represent extracted hardware engineering entities.
    * **Node Types**: Includes `ConceptNode` (principles/properties), `PatternNode` (verified solutions), and `FailureNode` (hazards/symptoms).
    * **White-Box Reasoning**: A new field in `RelationEdge` that stores the LLM's qualitative justification for a causal link, providing human-readable traceability for every edge.
* **Probabilistic Knowledge Graph (PKG)**: A hybrid database architecture where relationships are treated as mathematical probabilities rather than binary facts.
* **Neuro-Symbolic Consensus**: The orchestration of neural pattern recognition (LLM extraction) with symbolic logic (Ontology validation and weighted SQL accumulation).

### 2. The Physics & Ontology Layer
* **The Causal Logic Gatekeeper**: A strict validation engine that enforces architectural "Physics" by rejecting logically impossible relationships.
* **The Fundamental Law of Causality**: A rule within the **Ontology Matrix** stating that static "Properties" or "Principles" (e.g., Setup Time) cannot be causal agents; only "Phenomena" or "Processes" can exert force.
* **Auto-Correction Logic**: A self-healing mechanism that automatically flips inverted LLM logic—such as when an extraction claims a `Failure` "fixes" a `Pattern`.

### 3. Probabilistic Accumulation Math
* **Confidence vs. Weight**: 
    * **Confidence**: The initial probability (0.0–1.0) assigned by the LLM during a single extraction chunk.
    * **Weight**: The cumulative strength of an edge calculated in the database.
* **The 0.2 Damping Factor**: To prevent "runaway consensus" from a single repetitive document, new evidence increments the existing edge weight by a damped factor: $Weight_{new} = Weight_{current} + (Confidence \times 0.2)$.
* **Consensus Anchors**: Highly weighted edges (typically $Weight > 1.2$) that have been verified by multiple independent sources across the dataset.

### 4. Ingestion & Telemetry
* **Docling ETL**: A layout-aware PDF parsing pipeline that extracts text, Markdown tables, and preserves architectural schematics as image assets.
* **Semantic Cosine Chunking**: A technique that groups sentences into "atomic ideas" based on the cosine similarity of their embeddings, ensuring causal context is never fractured.
* **Context Health Monitoring**: A real-time telemetry system that tracks LLM context window usage percentage (`Ctx: X%`) and alerts the user when approaching the 95% "Danger Zone."