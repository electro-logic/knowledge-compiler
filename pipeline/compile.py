"""
The Knowledge Compiler core engine. 
In v3.1, legacy query methods have been removed to enforce a strict separation 
between graph construction and the Reasoning Engine.
"""

from typing import Any, Dict
from ir.schema import IRBatch
from extraction.extractor import KnowledgeExtractor
from graph.sqlite_store import SQLiteGraphStore
from vector.qdrant_store import QdrantVectorStore
from graph.resolver import ConceptResolver


class KnowledgeCompiler:
    def __init__(
        self,
        extractor: KnowledgeExtractor,
        graph_store: SQLiteGraphStore,
        vector_store: QdrantVectorStore,
        resolver: ConceptResolver
    ) -> None:
        self.extractor = extractor
        self.graph_store = graph_store
        self.vector_store = vector_store
        self.resolver = resolver

    def compile_chunk(self, text: str) -> None:
        """Processes a raw text chunk into validated graph nodes and edges."""
        # 1. Extract structured Intermediate Representation (IR)
        batch: IRBatch = self.extractor.extract(text)

        # 2. Resolve and merge entities (Canonicalization)
        # This step ensures that 'CDC' and 'Clock Domain Crossing' map to the same node.
        resolved_batch = self.resolver.resolve_batch(batch)

        # 3. Persist to Graph Store (SQLite)
        for concept in resolved_batch.concepts:
            self.graph_store.add_concept(concept)
        for pattern in resolved_batch.patterns:
            self.graph_store.add_pattern(pattern)
        for failure in resolved_batch.failures:
            self.graph_store.add_failure(failure)
        for evidence in resolved_batch.evidence:
            self.graph_store.add_evidence(evidence)
        for relation in resolved_batch.relations:
            self.graph_store.add_relation(relation)

        # 4. Sync to Vector Store (Qdrant) for semantic search
        # Concepts, Patterns, and Failures are indexed for high-dimensional retrieval.
        for concept in resolved_batch.concepts:
            self.vector_store.upsert_node(concept.id, concept.model_dump(), "concept")
        for pattern in resolved_batch.patterns:
            self.vector_store.upsert_node(pattern.id, pattern.model_dump(), "pattern")
        for failure in resolved_batch.failures:
            self.vector_store.upsert_node(failure.id, failure.model_dump(), "failure")

    # Legacy query() method removed in v3.1. 
    # Use ReasoningEngine.ask() for all graph-based queries.