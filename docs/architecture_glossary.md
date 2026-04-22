## Knowledge Compiler System Architecture

### Knowledge Representation
- **Knowledge Intermediate Representation (KIR)**: The structured schema used internally by the Knowledge Compiler to represent extracted information. It consists of `ConceptNode`, `PatternNode`, `FailureNode`, `EvidenceNode`, and `RelationEdge` objects.
- **IRBatch**: A container object that holds all extracted nodes and relations from a single text chunk.
- **Canonicalization**: The process of merging duplicate or semantically equivalent concepts into a single, enriched node to maintain a clean, non‑redundant knowledge graph.

### Graph Components
- **Node**: A discrete entity in the knowledge graph representing a concept, design pattern, failure mode, or piece of evidence.
- **Edge (Relation)**: A directed connection between two nodes specifying a semantic relationship (e.g., `causes`, `fixes`, `depends_on`).
- **Multi‑Hop Reasoning**: The ability to traverse multiple edges in sequence to answer complex questions that require connecting several pieces of information.

### Retrieval & Storage
- **Vector Embedding**: A numerical representation of text that captures its semantic meaning, enabling similarity search.
- **Vector Store**: A database (Qdrant in this system) that indexes embeddings and allows fast nearest‑neighbor search.
- **Graph Store**: A database (SQLite in this system) that persists nodes and edges, enabling graph traversal queries.
- **Semantic Expansion**: The hybrid retrieval strategy that first finds relevant nodes via vector similarity, then expands outward along graph edges to gather contextual reasoning paths.

### Extraction & Reasoning
- **Few‑Shot Prompting**: Providing the LLM with one or more examples of the desired input‑output format to improve structured extraction accuracy.
- **Self‑Healing**: An autonomous process that identifies isolated nodes (concepts with no connections) and attempts to infer missing relations using LLM reasoning.
- **Causal Logic Gatekeeper**: A validation step that prevents the insertion of logically inconsistent relations (e.g., reversed causality or cycles).