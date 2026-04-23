"""
Orchestrates knowledge extraction and incremental learning.
v3.2: Streamlined to use batch resolution and unified graph storage.
"""

import time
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
        self.ontology = OntologyValidator()

    def compile_chunk(self, chunk_text: str, source: str = "dataset", lexicon: str = "") -> None:
        batch = self.extractor.extract(chunk_text, lexicon)
        resolved_batch = self.resolver.resolve_batch(batch)

        # Apply the source tag to all nodes before saving
        for concept in resolved_batch.concepts:
            metadata = concept.dict() if hasattr(concept, "dict") else concept.model_dump()
            metadata["source"] = source
            self.graph_store.add_node(concept.id, "concept", metadata)
            self.vector_store.upsert_node(concept.id, metadata, "concept")

        for pattern in resolved_batch.patterns:
            metadata = pattern.dict() if hasattr(pattern, "dict") else pattern.model_dump()
            metadata["source"] = source
            self.graph_store.add_node(pattern.id, "pattern", metadata)
            self.vector_store.upsert_node(pattern.id, metadata, "pattern")

        for failure in resolved_batch.failures:
            metadata = failure.dict() if hasattr(failure, "dict") else failure.model_dump()
            metadata["source"] = source
            self.graph_store.add_node(failure.id, "failure", metadata)
            self.vector_store.upsert_node(failure.id, metadata, "failure")

        for edge in resolved_batch.relations:
            self.graph_store.add_relation(edge)

    def compile_document(self, chunks: List[Dict[str, Any]]) -> None:
        for chunk in chunks:
            text = chunk.get("text", "")
            if text:
                self.compile_chunk(text)