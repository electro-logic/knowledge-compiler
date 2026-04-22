"""
Orchestrates knowledge extraction and incremental learning.
v3.2: Streamlined to use batch resolution and unified graph storage.
"""

import time
from typing import List, Dict, Any
from extraction.extractor import KnowledgeExtractor
from ir.schema import IRBatch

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

    def compile_chunk(self, chunk_text: str) -> None:
        """Processes a raw text chunk into validated graph nodes and edges."""
        try:
            # 1. Extract raw IR
            batch: IRBatch = self.extractor.extract(chunk_text)

            # 2. Resolve and Canonicalize via Batch
            resolved_batch = self.resolver.resolve_batch(batch)

            # 3. Persist to Stores
            for concept in resolved_batch.concepts:
                self.graph_store.add_concept(concept)
                # FIXED: Route to Qdrant's upsert_node instead of non-existent add_concept
                self.vector_store.upsert_node(concept.id, concept.model_dump(), "concept")
                
            for pattern in resolved_batch.patterns:
                self.graph_store.add_pattern(pattern)
                self.vector_store.upsert_node(pattern.id, pattern.model_dump(), "pattern")
                
            for failure in resolved_batch.failures:
                self.graph_store.add_failure(failure)
                self.vector_store.upsert_node(failure.id, failure.model_dump(), "failure")
                
            for evidence in resolved_batch.evidence:
                self.graph_store.add_evidence(evidence)
                
            for relation in resolved_batch.relations:
                self.graph_store.add_relation(relation)

        except Exception as error:
            raise RuntimeError(f"Compilation failed: {error}")

    def compile_document(self, chunks: List[Dict[str, Any]]) -> None:
        for chunk in chunks:
            text = chunk.get("text", "")
            if text:
                self.compile_chunk(text)