"""
Orchestrates knowledge extraction, validation, and incremental learning.
v4.1: Upgraded for Probabilistic Knowledge Graph (PKG) integration. Delegates consensus math directly to the storage layer.
"""
from typing import List, Dict, Any

from extraction.extractor import KnowledgeExtractor
from ir.schema import IRBatch, RelationEdge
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
        self.ontology = OntologyValidator()

    def compile_chunk(self, chunk_text: str, source: str = "dataset", lexicon: str = "", is_densify: bool = False) -> None:
        """Extracts, resolves, and validates knowledge before persisting to storage."""
        batch = self.extractor.extract(chunk_text, lexicon)
        resolved_batch = self.resolver.resolve_batch(batch)

        if not is_densify:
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

        raw_edges = [edge.model_dump() for edge in resolved_batch.relations]
        valid_edges_data = self.ontology.validate_edges(raw_edges, resolved_batch.concepts)

        if is_densify:
            clean_edges = []
            for edge in valid_edges_data:
                src_exists = self.graph_store.get_concept_context(edge["source"])
                tgt_exists = self.graph_store.get_concept_context(edge["target"])
                if src_exists and tgt_exists:
                    clean_edges.append(edge)
                else:
                    print(f"  [DENSIFY] Blocked ghost edge: [{edge['source']}] -> [{edge['target']}]")
            valid_edges_data = clean_edges

        for edge_data in valid_edges_data:
            new_edge = RelationEdge(**edge_data)
            self.graph_store.add_relation(new_edge)
            print(f"  [GRAPH] Upserted neural edge: [{edge_data['source']}] --{edge_data['relation']}--> [{edge_data['target']}]")

    def compile_document(self, chunks: List[Dict[str, Any]], is_densify: bool = False) -> None:
        """Sequentially processes document chunks."""
        for chunk in chunks:
            text = chunk.get("text", "")
            if text:
                self.compile_chunk(text, is_densify=is_densify)