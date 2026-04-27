# FILE: pipeline/compile.py
"""
Orchestrates knowledge extraction, validation, and incremental learning.
v4.7: Added Direct Cloud JSON Ingestion bypass.
"""
import logging
from typing import List, Dict, Any
from ir.schema import IRBatch, RelationEdge


class KnowledgeCompiler:
    def __init__(
        self,
        extractor: Any,
        graph_store: Any,
        vector_store: Any,
        resolver: Any
    ) -> None:
        self.extractor = extractor
        self.graph_store = graph_store
        self.vector_store = vector_store
        self.resolver = resolver
        self.ontology = getattr(resolver, 'ontology', None)
        self.logger = logging.getLogger(__name__)
        
        self.stats = {
            "edges_processed": 0,
            "edges_dropped": 0,
            "max_context_usage": 0.0
        }

    def reset_stats(self) -> None:
        """Resets telemetry metrics before starting a new ingestion phase."""
        self.stats = {"edges_processed": 0, "edges_dropped": 0, "max_context_usage": 0.0}

    def compile_chunk(self, chunk_text: str, source: str = "dataset", lexicon: str = "", is_densify: bool = False) -> IRBatch:
        """Extracts, resolves, and validates knowledge from a raw text chunk."""
        batch = self.extractor.extract(chunk_text, lexicon)
        
        if hasattr(batch, 'metadata') and 'usage_pct' in batch.metadata:
            usage = batch.metadata['usage_pct']
            self.stats["max_context_usage"] = max(self.stats["max_context_usage"], usage)

        return self._process_and_commit_batch(batch, source, is_densify)

    def compile_pre_extracted_batch(self, batch_data: Dict[str, Any], source: str = "cloud_dataset") -> IRBatch:
        """
        Directly injects a pre-extracted JSON payload (e.g., from ChatGPT) into the graph.
        Bypasses local LLM extraction but enforces strict resolution and ontology physics.
        """
        try:
            # 1. Enforce strict Pydantic KIR v4.6 Validation
            batch = IRBatch.model_validate(batch_data)
        except Exception as error:
            self.logger.error(f"Cloud JSON failed Schema Validation: {error}")
            return IRBatch()
            
        # 2. Inject empty telemetry to prevent CLI Runner crashes
        batch.metadata = {
            "usage_pct": 0.0,
            "is_danger": False,
            "token_estimate": 0
        }

        # 3. Pass to the standard resolver and gatekeeper pipeline
        return self._process_and_commit_batch(batch, source, is_densify=False)

    def _process_and_commit_batch(self, batch: IRBatch, source: str, is_densify: bool) -> IRBatch:
        """Internal unified logic for resolving, validating, and persisting an IRBatch."""
        resolved_batch = self.resolver.resolve_batch(batch)

        nodes_batch = []
        qdrant_batch = []

        if not is_densify:
            for node_list, node_type in [
                (resolved_batch.concepts, "concept"),
                (resolved_batch.patterns, "pattern"),
                (resolved_batch.failures, "failure")
            ]:
                for node in node_list:
                    metadata = node.model_dump()
                    metadata["source"] = source
                    nodes_batch.append((node.id, node_type, metadata))
                    qdrant_batch.append((node.id, metadata, node_type))

            if nodes_batch:
                self.graph_store.add_nodes_batch(nodes_batch)
                if hasattr(self.vector_store, "upsert_nodes_batch"):
                    self.vector_store.upsert_nodes_batch(qdrant_batch)
                else:
                    for q_id, q_meta, q_type in qdrant_batch:
                        self.vector_store.upsert_node(q_id, q_meta, q_type)

        raw_edges = [edge.model_dump() for edge in resolved_batch.relations]
        valid_edges_data = self.resolver.ontology.validate_edges(raw_edges, resolved_batch.concepts)
        
        self.stats["edges_processed"] += len(raw_edges)
        self.stats["edges_dropped"] += (len(raw_edges) - len(valid_edges_data))

        if is_densify:
            valid_edges_data = [
                e for e in valid_edges_data 
                if self.graph_store.get_concept_context(e["source"]) and 
                   self.graph_store.get_concept_context(e["target"])
            ]

        if valid_edges_data:
            relations_batch = [RelationEdge(**edge_data) for edge_data in valid_edges_data]
            self.graph_store.add_relations_batch(relations_batch)
            
        return batch

    def compile_document(self, chunks: List[Dict[str, Any]], is_densify: bool = False) -> None:
        """Processes document chunks as an atomic sequence."""
        for chunk in chunks:
            text = chunk.get("text", "")
            if text:
                self.compile_chunk(text, is_densify=is_densify)