"""
Orchestrates knowledge extraction, validation, and incremental learning.
v3.3: Integrated Ontology Validation to enforce graph physics and logic.
"""
from typing import List, Dict, Any
from extraction.extractor import KnowledgeExtractor
from ir.schema import IRBatch
from graph.ontology_validator import OntologyValidator

class KnowledgeCompiler:
    def __init__(
        self,
        extractor: KnowledgeExtractor,
        graph_store: Any,
        vector_store: Any,
        resolver: Any
    ) -> None:
        self.extractor = extractor
        self.graph_store = graph_store
        self.vector_store = vector_store
        self.resolver = resolver
        # Initialize the Physics Engine for the graph
        self.ontology = OntologyValidator()

    def compile_chunk(self, chunk_text: str, source: str = "dataset", lexicon: str = "") -> None:
        """Extracts, resolves, and validates knowledge before persisting to storage."""
        # 1. Extract raw IR from LLM
        batch = self.extractor.extract(chunk_text, lexicon)
        
        # 2. Resolve entities (merging nodes via Qdrant/SQLite)
        resolved_batch = self.resolver.resolve_batch(batch)

        # 3. Apply the source tag and persist nodes
        for concept in resolved_batch.concepts:
            metadata = concept.model_dump()
            metadata["source"] = source
            self.graph_store.add_node(concept.id, "concept", metadata)
            self.vector_store.upsert_node(concept.id, metadata, "concept")

        for pattern in resolved_batch.patterns:
            metadata = pattern.model_dump()
            metadata["source"] = source
            self.graph_store.add_node(pattern.id, "pattern", metadata)
            self.vector_store.upsert_node(pattern.id, metadata, "pattern")

        for failure in resolved_batch.failures:
            metadata = failure.model_dump()
            metadata["source"] = source
            self.graph_store.add_node(failure.id, "failure", metadata)
            self.vector_store.upsert_node(failure.id, metadata, "failure")

        # 4. Validate and persist Edges (The Physics Filter)
        # Convert RelationEdge objects to dictionaries for the validator
        raw_edges = [edge.model_dump() for edge in resolved_batch.relations]
        valid_edges_data = self.ontology.validate_edges(raw_edges)
        
        # Re-map valid dictionaries back to the graph store
        for edge_data in valid_edges_data:
            # Re-instantiate as RelationEdge to ensure schema integrity if needed, 
            # or pass dictionary if add_relation handles it.
            self.graph_store.add_relation(resolved_batch.relations[0].__class__(**edge_data))

    def compile_document(self, chunks: List[Dict[str, Any]]) -> None:
        """Sequentially processes document chunks."""
        for chunk in chunks:
            text = chunk.get("text", "")
            if text:
                self.compile_chunk(text)