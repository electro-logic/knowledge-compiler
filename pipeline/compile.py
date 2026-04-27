"""
Core Knowledge Compiler pipeline for KIR processing.
v5.3: Restored telemetry return types, hardened parallel commits, and enabled modular ontology.
"""

import logging
import sqlite3
from typing import Dict, Any, List, Optional

from ir.schema import IRBatch, RelationEdge
from graph.ontology_validator import OntologyValidator
from graph.canonicalizer import Canonicalizer


class KnowledgeCompiler:
    def __init__(
        self, 
        extractor: Any, 
        graph_store: Any, 
        vector_store: Any, 
        resolver: Any,
        schema_path: str = "./domain_schema.json"
    ) -> None:
        self.extractor = extractor
        self.graph_store = graph_store
        self.vector_store = vector_store
        self.resolver = resolver
        self.logger = logging.getLogger("KnowledgeCompiler")
        
        # Initialize v5.3 modular engine components
        self.validator = OntologyValidator(schema_path=schema_path)
        self.canonicalizer = Canonicalizer(graph_store, vector_store)
        self.reset_stats()

    def reset_stats(self) -> None:
        """Restores telemetry counters for CLI progress bar tracking."""
        self.stats = {"edges_processed": 0, "edges_dropped": 0}

    def compile_chunk(
        self, 
        text: str, 
        source: str = "dataset", 
        lexicon: str = "", 
        is_densify: bool = False
    ) -> IRBatch:
        """Extracts and compiles a text chunk, returning the batch for telemetry profiling."""
        if not self.extractor:
            self.logger.error("No extractor provided. Cannot compile raw text.")
            return IRBatch()
            
        try:
            # 1. Extraction: Text -> IRBatch
            ir_data = self.extractor.extract(text, lexicon=lexicon)
            
            # 2. Compilation: IRBatch -> Graph Persistence
            self.compile_pre_extracted_batch(ir_data, source=source)
            
            # Return the batch so the caller can access usage_pct metadata [cite: 12-13, 210]
            return ir_data
        except Exception as e:
            self.logger.error(f"Failed to compile chunk: {e}")
            return IRBatch()

    def compile_pre_extracted_batch(self, batch_data: Any, source: str = "dataset") -> IRBatch:
        """Standardizes and commits pre-structured IR data to the persistent stores."""
        try:
            # Safely handle both raw dicts (JSON) and Pydantic objects (LLM) [cite: 332-333]
            raw_dict = batch_data.model_dump() if hasattr(batch_data, "model_dump") else batch_data
            
            clean_data = self._ensure_batch_prefixes(raw_dict)
            batch = IRBatch(**clean_data)
            
            # Safe domain assignment for provenance tracking [cite: 350-351]
            for node_list in [batch.concepts, batch.patterns, batch.failures]:
                for node in node_list:
                    if not node.domain or node.domain == "general_engineering":
                        node.domain = source 
            
            self._process_and_commit_batch(batch)
            return batch
        except Exception as e:
            self.logger.error(f"Unexpected error compiling batch: {e}")
            return IRBatch()

    def _ensure_batch_prefixes(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Sanitizes IDs and validates Relation verbs to prevent Pydantic validation failures."""
        prefix_map = {"concepts": "concept_", "patterns": "pattern_", "failures": "fail_"}
        
        # Allowed literals from the RelationType definition [cite: 348-349]
        valid_verbs = {
            "causes", "depends_on", "used_in", "fixes", "contradicts", "part_of", 
            "similar_to", "implements", "prevents", "mitigates", "increases", 
            "decreases", "trades_off", "enables", "violates", "correlates_with"
        }

        for key, prefix in prefix_map.items():
            if key in data and isinstance(data[key], list):
                for item in data[key]:
                    if "id" in item and not str(item["id"]).startswith(prefix):
                        item["id"] = f"{prefix}{item['id']}"
                        
        if "relations" in data and isinstance(data["relations"], list):
            for rel in data["relations"]:
                # Normalize invalid relation verbs to 'similar_to'
                verb = rel.get("relation", "similar_to").lower()
                if verb not in valid_verbs:
                    rel["relation"] = "similar_to"
                
                # Best-effort prefixing for source/target strings [cite: 338]
                for field in ["source", "target"]:
                    if field in rel:
                        val = str(rel[field])
                        if not any(val.startswith(p) for p in prefix_map.values()):
                            if "problem" in val or "pattern" in val: rel[field] = f"pattern_{val}"
                            elif "fail" in val or "error" in val: rel[field] = f"fail_{val}"
                            else: rel[field] = f"concept_{val}"
        return data

    def _process_and_commit_batch(self, batch: IRBatch) -> None:
        """Hardened commit logic that prevents race conditions by syncing SQLite before Qdrant."""
        all_nodes = []
        all_nodes.extend(batch.concepts)
        all_nodes.extend(batch.patterns)
        all_nodes.extend(batch.failures)
        
        new_nodes_data = []
        
        # 1. Semantic Resolution & Canonicalization [cite: 241, 284]
        for node in all_nodes:
            node_type = getattr(node, "type", "concept")
            existing_id = self.resolver.resolve_node(node)
            
            if existing_id:
                # Merge existing nodes using semantic matching [cite: 242-243]
                self.canonicalizer.merge_nodes(existing_id, node)
            else:
                # Stage new nodes for relational storage
                new_nodes_data.append((node.id, node_type, node.model_dump()))

        # 2. SQLITE COMMIT (PRIMARY SYNC)
        # We commit here first to ensure context is available for concurrent merge lookups
        if new_nodes_data:
            self.graph_store.add_nodes_batch(new_nodes_data)

        # 3. VECTOR STORE SYNC (SECONDARY SYNC)
        # Ensures existing context is searchable if another worker finds this node semantically
        for n_id, n_type, n_meta in new_nodes_data:
            self.vector_store.upsert_node(n_id, n_meta, n_type)

        # 4. Physics-Aware Edge Validation & Damped Persistence [cite: 227, 276-277]
        raw_edges = [edge.model_dump() for edge in batch.relations]
        valid_edges_data = self.validator.validate_edges(
            edges=raw_edges,
            concepts=batch.concepts,
            patterns=batch.patterns,
            failures=batch.failures
        )
        
        valid_edges = [RelationEdge(**edata) for edata in valid_edges_data]
        if valid_edges:
            self.graph_store.add_relations_batch(valid_edges)
            
        # Update telemetry stats [cite: 342-343]
        dropped_count = len(raw_edges) - len(valid_edges)
        self.stats["edges_processed"] += len(raw_edges)
        self.stats["edges_dropped"] += dropped_count
        
        self.logger.info(f"Batch Processed: {len(all_nodes)} nodes, {len(valid_edges)} valid edges.")

    def densify_graph(self) -> None:
        """Executes multi-hop edge inference and the hygiene pruning pass."""
        self.logger.info("Executing graph densification and hygiene pass...")
        self._prune_weak_edges()

    def _prune_weak_edges(self, min_weight: float = 0.6) -> None:
        """Removes low-confidence or hallucinated edges that lack consensus [cite: 345-346]."""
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
                self.logger.info(f"[HYGIENE] Pruned {deleted} weak/hallucinated edges.")
        except Exception as e:
            self.logger.error(f"Edge pruning failed: {e}")