"""
Orchestrates the compilation of KIR batches into the global knowledge graph.
v6.6: Patched explicit node typing to resolve Pydantic schema attribute errors.
"""
import hashlib
import json
import logging
import math
from typing import Dict, Any

from ir.schema import IRBatch

class KnowledgeCompiler:
    def __init__(self, extractor: Any, graph_store: Any, vector_store: Any):
        self.extractor = extractor
        self.graph_store = graph_store
        self.vector_store = vector_store
        self.logger = logging.getLogger("KnowledgeCompiler")
        self.stats = {"nodes": 0, "edges_processed": 0, "edges_dropped": 0}

    def compile_chunk(self, text: str, source: str, lexicon: str = "", is_densify: bool = False) -> IRBatch:
        """Extracts and commits a batch of knowledge from a raw text chunk."""
        batch = self.extractor.extract(text, lexicon=lexicon)
        self._process_and_commit_batch(batch, source_file=source)
        return batch

    def compile_pre_extracted_batch(self, data: Dict[str, Any], source: str) -> IRBatch:
        """Directly ingests pre-extracted JSON, bypassing the LLM extraction loop."""
        batch = IRBatch(**data)
        self._process_and_commit_batch(batch, source_file=source)
        return batch

    def _process_and_commit_batch(self, batch: IRBatch, source_file: str) -> None:
        """Commits nodes and edges using Source-Normalized Consensus logic."""
        
        # 1. Upsert Nodes (FIXED: Explicitly bind the node_type string to the lists)
        node_groups = [
            ("concept", batch.concepts),
            ("pattern", batch.patterns),
            ("failure", batch.failures)
        ]
        
        for node_type, node_list in node_groups:
            for node in node_list:
                # Pass the node_type explicitly instead of relying on node.type
                self.graph_store.upsert_node(node.id, node.model_dump(), node_type)
                self.vector_store.upsert_node(node.id, node.model_dump(), node_type)
                self.stats["nodes"] += 1

        # 2. Commit Edges with Consensus Tracking
        for rel in batch.relations:
            self.stats["edges_processed"] += 1
            
            # Create a deterministic ID to prevent UNIQUE constraint collisions
            deterministic_id = hashlib.md5(
                f"{rel.source}_{rel.relation}_{rel.target}".encode()
            ).hexdigest()[:12]
            
            # Check for existing consensus
            existing = self.graph_store.get_edge(deterministic_id)
            if existing:
                # Update existing edge: Aggregate sources and confidence
                sources = set(json.loads(existing.get("source_files", "[]")))
                sources.add(source_file)
                new_citation_count = existing["citation_count"] + 1
                
                # Consensus Weight: Confidence * (1 + ln(unique_sources))
                consensus_factor = 1.0 + math.log(len(sources))
                new_weight = (rel.confidence * consensus_factor)
                
                self.graph_store.update_edge_consensus(
                    deterministic_id,
                    weight=new_weight,
                    citation_count=new_citation_count,
                    source_files=json.dumps(list(sources))
                )
            else:
                # New edge: Initialize with single source
                rel.id = deterministic_id
                rel_data = rel.model_dump()
                rel_data["source_files"] = json.dumps([source_file])
                self.graph_store.insert_edge(rel_data)

    def densify_graph(self) -> None:
        """Refines the graph by pruning weak, non-consensus edges."""
        self.logger.info("Starting graph densification pass...")
        self._prune_weak_edges(min_weight=0.7, min_sources=1)

    def _prune_weak_edges(self, min_weight: float, min_sources: int) -> None:
        """Removes edges that lack multi-source corroboration or high confidence."""
        edges = self.graph_store.get_all_edges()
        dropped = 0
        for edge in edges:
            sources = json.loads(edge.get("source_files", "[]"))
            # High-priority rule: If weight is low AND only one person said it, drop it.
            if edge["weight"] < min_weight and len(sources) <= min_sources:
                self.graph_store.delete_edge(edge["id"])
                dropped += 1
                
        self.stats["edges_dropped"] = dropped
        self.logger.info(f"Pruned {dropped} low-consensus edges.")

    def reset_stats(self) -> None:
        self.stats = {"nodes": 0, "edges_processed": 0, "edges_dropped": 0}