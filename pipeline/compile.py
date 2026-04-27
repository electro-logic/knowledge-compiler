"""
Core Knowledge Compiler pipeline.
v5.0: Integrated Ontology Validation, Canonical Node Merging, and Edge Pruning.
"""
import logging
import sqlite3
from typing import Dict, Any, List, Optional
from pydantic import ValidationError

from ir.schema import IRBatch, RelationEdge
from graph.ontology_validator import OntologyValidator
from graph.canonicalizer import Canonicalizer

class KnowledgeCompiler:
    def __init__(self, extractor: Any, graph_store: Any, vector_store: Any, resolver: Any) -> None:
        self.extractor = extractor
        self.graph_store = graph_store
        self.vector_store = vector_store
        self.resolver = resolver
        self.logger = logging.getLogger("KnowledgeCompiler")
        
        # v5.0 Engine Components
        self.validator = OntologyValidator()
        self.canonicalizer = Canonicalizer(graph_store, vector_store)

    def compile_chunk(self, text: str, source: str = "dataset", lexicon: str = "", is_densify: bool = False) -> None:
        """Extracts and compiles a single text chunk into the knowledge graph."""
        if not self.extractor:
            self.logger.error("No extractor provided. Cannot compile raw text.")
            return
            
        try:
            ir_data = self.extractor.extract(text, lexicon=lexicon)
            self.compile_pre_extracted_batch(ir_data, source=source)
        except Exception as e:
            self.logger.error(f"Failed to compile chunk: {e}")

    def compile_pre_extracted_batch(self, batch_data: Dict[str, Any], source: str = "dataset") -> None:
        """Processes pre-structured JSON IR data through the v5.0 pipeline."""
        try:
            clean_data = self._ensure_batch_prefixes(batch_data)
            batch = IRBatch(**clean_data)
            
            # Ensure source metadata is tracked for the nodes
            for node_list in [batch.concepts, batch.patterns, batch.failures]:
                for node in node_list:
                    if not hasattr(node, 'domain') or node.domain == "general_engineering":
                        node.domain = source # Store the source origin temporarily here or in metadata
            
            self._process_and_commit_batch(batch)
        except ValidationError as e:
            self.logger.error(f"Schema validation failed during batch ingestion: {e}")
        except Exception as e:
            self.logger.error(f"Unexpected error compiling batch: {e}")

    def _ensure_batch_prefixes(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Automatically sanitizes and prefixes IDs to prevent namespace collisions."""
        prefix_map = {"concepts": "concept_", "patterns": "pattern_", "failures": "fail_"}
        
        for key, prefix in prefix_map.items():
            if key in data and isinstance(data[key], list):
                for item in data[key]:
                    if "id" in item and not item["id"].startswith(prefix):
                        item["id"] = f"{prefix}{item['id']}"
                        
        if "relations" in data and isinstance(data["relations"], list):
            for rel in data["relations"]:
                for field, prefix in [("source", ""), ("target", "")]:
                    if field in rel:
                        val = rel[field]
                        # Best-effort prefixing for relations if missing
                        if not any(val.startswith(p) for p in prefix_map.values()):
                            if "problem" in val or "pattern" in val: rel[field] = f"pattern_{val}"
                            elif "fail" in val or "error" in val: rel[field] = f"fail_{val}"
                            else: rel[field] = f"concept_{val}"
                            
        return data

    def _process_and_commit_batch(self, batch: IRBatch) -> None:
        """Canonicalizes nodes, validates physics, and persists the batch."""
        all_nodes = []
        all_nodes.extend(batch.concepts)
        all_nodes.extend(batch.patterns)
        all_nodes.extend(batch.failures)

        new_nodes_batch = []
        
        # 1. Canonicalization Pass
        for node in all_nodes:
            node_type = getattr(node, "type", "pattern" if hasattr(node, "problem") else "unknown")
            
            # Resolve against existing graph (Returns ID if semantic match > 0.90)
            existing_id = self.resolver.resolve_concept(node.name, node.description)
            
            if existing_id:
                self.canonicalizer.merge_nodes(existing_id, node)
            else:
                new_nodes_batch.append((node.id, node_type, node.model_dump()))
                self.vector_store.upsert_node(node.id, node.model_dump(), node_type)

        if new_nodes_batch:
            self.graph_store.add_nodes_batch(new_nodes_batch)

        # 2. Physics-Aware Edge Validation
        raw_edges = [edge.model_dump() for edge in batch.relations]
        valid_edges_data = self.validator.validate_edges(
            edges=raw_edges,
            concepts=batch.concepts,
            patterns=batch.patterns,
            failures=batch.failures
        )

        valid_edges = [RelationEdge(**edata) for edata in valid_edges_data]
        
        # 3. Damped Accumulation Commit
        if valid_edges:
            self.graph_store.add_relations_batch(valid_edges)
            
        dropped = len(raw_edges) - len(valid_edges)
        self.logger.info(f"Processed {len(all_nodes)} nodes. Validated {len(valid_edges)} edges (Dropped {dropped} hallucinations).")

    def densify_graph(self) -> None:
        """Triggers multi-hop edge inference and runs the Graph Hygiene pruner."""
        self.logger.info("Executing graph densification and hygiene pass...")
        # (Standard densification logic involving multi-hop bridging goes here...)
        
        # v5.0 Hygiene: Prune dead LLM hallucinations
        self._prune_weak_edges()

    def _prune_weak_edges(self, min_weight: float = 0.6) -> None:
        """Deletes edges that lack consensus or violate physics-induced weight decay."""
        try:
            with sqlite3.connect(self.graph_store.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute(
                    "DELETE FROM edges WHERE weight < ? AND citation_count <= 1", 
                    (min_weight,)
                )
                deleted = cursor.rowcount
                conn.commit()
            if deleted > 0:
                self.logger.info(f"[HYGIENE] Pruned {deleted} weak/hallucinated edges from the database.")
        except Exception as e:
            self.logger.error(f"Edge pruning failed: {e}")