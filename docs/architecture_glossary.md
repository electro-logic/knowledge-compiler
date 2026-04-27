## Knowledge Compiler System Architecture (v4.0)

### Knowledge Representation
- **Knowledge Intermediate Representation (KIR)**: The structured schema used internally to represent extracted information (`ConceptNode`, `PatternNode`, `FailureNode`, `EvidenceNode`).
- **Probabilistic Knowledge Graph (PKG)**: A graph database where edges are not absolute binary facts, but mathematically weighted probabilities based on citation counts and source authority.
- **Neuro-Symbolic AI**: An architecture that combines the pattern-recognition of neural networks (LLMs, Vector Embeddings) with the strict deterministic logic of symbolic graphs (SQLite Edges, Causal Physics).

### Ingestion & Processing
- **Embedding-Based Semantic Chunking**: A technique that groups sentences into chunks by calculating the cosine similarity of their vector embeddings. A chunk boundary is only created when the semantic meaning shifts, preventing fractured context.
- **Densification**: A secondary pipeline pass that forces the graph to search for overlapping nodes and edges, incrementing the mathematical consensus weight of highly cited engineering patterns.

### Retrieval & Storage
- **Vector Store (Qdrant)**: Indexes embeddings and allows fast nearest-neighbor search to find the entry point into the graph.
- **Graph Store (SQLite)**: Persists nodes and probabilistic edges. Enforces `UNIQUE` constraints and calculates neural weights `ON CONFLICT`.
- **Causal Logic Gatekeeper**: A strict validation ontology matrix that rejects physically impossible relationships (e.g., preventing a static "Property" from "Causing" a failure).