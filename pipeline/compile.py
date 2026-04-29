"""
Knowledge graph compilation pipeline for Knowledge Compiler v6.7.

KnowledgeCompiler is the single entry point for committing extracted knowledge
into the persistent graph stores (SQLite + Qdrant).  It handles both LLM-fresh
extractions (compile_chunk) and pre-extracted JSON bypass (compile_pre_extracted_batch).

Consensus formula: weight = min(1.0, 1 - (1 - confidence)^n_sources).
Edge identity is a deterministic MD5 hash of source_relation_target, so
overlapping extractions across chunks naturally merge rather than duplicate.

# TODO(v6.8): Make densify_graph threshold configurable via CLI flag so
# users can trade graph density against recall without editing source code.
"""
import hashlib
import json
import logging
from typing import Any, Dict, List

from ir.schema import IRBatch


class KnowledgeCompiler:
    """Commits IRBatch objects to the graph and vector stores with consensus tracking."""

    def __init__(self, extractor: Any, graph_store: Any, vector_store: Any) -> None:
        self.extractor = extractor
        self.graph_store = graph_store
        self.vector_store = vector_store
        self.logger = logging.getLogger("KnowledgeCompiler")
        self.stats: Dict[str, int] = {"nodes": 0, "edges_processed": 0, "edges_dropped": 0}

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
        node_groups = [
            ("concept", batch.concepts),
            ("pattern", batch.patterns),
            ("failure", batch.failures)
        ]

        all_nodes = []
        for node_type, node_list in node_groups:
            for node in node_list:
                all_nodes.append((node.id, node.model_dump(), node_type))
                self.stats["nodes"] += 1

        if all_nodes:
            self.graph_store.upsert_nodes_batch(all_nodes)
            self.vector_store.upsert_nodes_batch(all_nodes)

        for rel in batch.relations:
            self.stats["edges_processed"] += 1
            deterministic_id = hashlib.md5(
                f"{rel.source}_{rel.relation}_{rel.target}".encode()
            ).hexdigest()[:12]
            
            existing = self.graph_store.get_edge(deterministic_id)
            if existing:
                sources = set(json.loads(existing.get("source_files", "[]")))
                sources.add(source_file)
                new_citation_count = existing["citation_count"] + 1
                # Bounded Bayesian update: each new corroborating source reduces remaining uncertainty
                new_weight = min(1.0, 1.0 - (1.0 - rel.confidence) ** len(sources))
                
                self.graph_store.update_edge_consensus(
                    deterministic_id,
                    weight=new_weight,
                    citation_count=new_citation_count,
                    source_files=json.dumps(list(sources))
                )
            else:
                rel.id = deterministic_id
                rel_data = rel.model_dump()
                rel_data["source_files"] = json.dumps([source_file])
                self.graph_store.insert_edge(rel_data)

    def densify_graph(self) -> None:
        """Prunes low-consensus, single-source edges to reduce graph noise."""
        self.logger.info("Phase 3: Graph Densification")
        self._prune_weak_edges(min_weight=0.8, min_sources=1)

    def _prune_weak_edges(self, min_weight: float, min_sources: int) -> None:
        """Deletes edges below the weight threshold that have only one source file."""
        edges = self.graph_store.get_all_edges()
        dropped = 0
        for edge in edges:
            try:
                sources = json.loads(edge.get("source_files", "[]"))
            except (json.JSONDecodeError, TypeError):
                sources = []
            if edge["weight"] < min_weight and len(sources) <= min_sources:
                self.graph_store.delete_edge(edge["id"])
                dropped += 1

        self.stats["edges_dropped"] = dropped
        self.logger.info(f"Pruned {dropped} low-consensus edges (threshold: {min_weight}).")

    def reset_stats(self) -> None:
        self.stats = {"nodes": 0, "edges_processed": 0, "edges_dropped": 0}