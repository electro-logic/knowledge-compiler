"""
Orchestrates knowledge extraction, validation, and incremental learning.
v4.4: Integrated with Clean CLI for real-time telemetry and silent batch processing.
"""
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
        
        # Aggregated telemetry and quality stats
        self.stats = {
            "edges_processed": 0,
            "edges_dropped": 0,
            "max_context_usage": 0.0
        }

    def reset_stats(self) -> None:
        """Resets telemetry metrics before starting a new ingestion phase."""
        self.stats = {"edges_processed": 0, "edges_dropped": 0, "max_context_usage": 0.0}

    def compile_chunk(self, chunk_text: str, source: str = "dataset", lexicon: str = "", is_densify: bool = False) -> IRBatch:
        """
        Extracts, resolves, and validates knowledge from a text chunk.
        Returns the IRBatch for telemetry tracking in the CLI runner.
        """
        # Extraction & Resolution
        batch = self.extractor.extract(chunk_text, lexicon)
        
        # Track peak context window usage for the CLI dashboard
        if hasattr(batch, 'metadata') and 'usage_pct' in batch.metadata:
            usage = batch.metadata['usage_pct']
            self.stats["max_context_usage"] = max(self.stats["max_context_usage"], usage)

        resolved_batch = self.resolver.resolve_batch(batch)

        nodes_batch = []
        qdrant_batch = []

        # 1. Prepare Nodes for Bulk Transaction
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

            # --- BULK UPSERT: SQLITE & QDRANT ---
            if nodes_batch:
                self.graph_store.add_nodes_batch(nodes_batch)
                # Ensure vector store supports batching
                if hasattr(self.vector_store, "upsert_nodes_batch"):
                    self.vector_store.upsert_nodes_batch(qdrant_batch)
                else:
                    # Fallback for older vector store implementations
                    for q_id, q_meta, q_type in qdrant_batch:
                        self.vector_store.upsert_node(q_id, q_meta, q_type)

        # 2. Apply Causal Logic Gatekeeper
        raw_edges = [edge.model_dump() for edge in resolved_batch.relations]
        # Use the resolver's ontology validator
        valid_edges_data = self.resolver.ontology.validate_edges(raw_edges, resolved_batch.concepts)
        
        # Telemetry: Track invalid physics relations
        self.stats["edges_processed"] += len(raw_edges)
        self.stats["edges_dropped"] += (len(raw_edges) - len(valid_edges_data))

        # Handle Multi-Hop Densification
        if is_densify:
            valid_edges_data = [
                e for e in valid_edges_data 
                if self.graph_store.get_concept_context(e["source"]) and 
                   self.graph_store.get_concept_context(e["target"])
            ]

        # 3. Commit Validated Relations in Bulk
        if valid_edges_data:
            relations_batch = [RelationEdge(**edge_data) for edge_data in valid_edges_data]
            self.graph_store.add_relations_batch(relations_batch)
            
        return batch # Pass batch metadata back to the CLI runner

    def compile_document(self, chunks: List[Dict[str, Any]], is_densify: bool = False) -> None:
        """Processes document chunks as an atomic sequence."""
        for chunk in chunks:
            text = chunk.get("text", "")
            if text:
                self.compile_chunk(text, is_densify=is_densify)