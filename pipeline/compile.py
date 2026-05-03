"""
Knowledge graph compilation pipeline for Knowledge Compiler v6.8.

KnowledgeCompiler is the single entry point for committing extracted knowledge
into the persistent graph stores (SQLite + Qdrant).  It handles both LLM-fresh
extractions (compile_chunk) and pre-extracted JSON bypass (compile_pre_extracted_batch).

Consensus formula (v6.8 Logarithmic-Scaled):
  boost   = log1p(n_sources) / log1p(5)          # 0 at n=1, 1.0 at n=5+
  weight  = min(1.0, confidence * (1 + 0.2 * boost))
  Max boost: +20% for 5+ corroborating sources.
  This grows much more slowly than the old Bayesian formula so weight
  distribution stays meaningful (old formula: 96% of edges hit 1.0).

Edge identity is a deterministic MD5 hash of source_relation_target, so
overlapping extractions across chunks naturally merge rather than duplicate.
"""
import hashlib
import json
import logging
import math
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

    def compile_chunk(self, text: str, source: str, lexicon: str = "") -> IRBatch:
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
            # Guard: null-sentinel endpoints should have been dropped by IRBatch
            # validator, but keep a belt-and-suspenders check here.
            null_sentinels = {"none", "null", "unknown", "n/a", "undefined", ""}
            if (str(rel.source).strip().lower() in null_sentinels or
                    str(rel.target).strip().lower() in null_sentinels):
                self.logger.warning(
                    f"Dropping edge with null endpoint: {rel.source} → {rel.target}"
                )
                self.stats["edges_dropped"] += 1
                continue

            self.stats["edges_processed"] += 1
            deterministic_id = hashlib.md5(
                f"{rel.source}_{rel.relation}_{rel.target}".encode()
            ).hexdigest()[:12]

            existing = self.graph_store.get_edge(deterministic_id)
            if existing:
                sources = set(json.loads(existing.get("source_files", "[]")))
                sources.add(source_file)
                new_citation_count = existing["citation_count"] + 1
                # Logarithmic-Scaled Consensus (v6.8): grows slowly so weights stay
                # meaningful; old Bayesian formula saturated 96% of edges to 1.0.
                boost = math.log1p(len(sources)) / math.log1p(5)
                new_weight = min(1.0, rel.confidence * (1.0 + 0.2 * boost))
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
        """Prunes low-consensus single-source edges to reduce graph noise.

        Threshold (v6.8): with the new logarithmic formula a single-source edge
        at confidence 0.75 has weight ≈ 0.81.  Pruning below 0.72 removes edges
        where confidence was < 0.67 — plausible but weakly-supported claims.
        """
        self.logger.info("Phase 3: Graph Densification")
        self._prune_weak_edges(min_weight=0.72, min_sources=1)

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