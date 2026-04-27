# FILE: pipeline/compile.py
"""
Orchestrates knowledge extraction, validation, and incremental learning.
v4.8: Added cloud data sanitization and auto-prefixing to maintain strict schema compatibility.
"""
import logging
from typing import List, Dict, Any, Set
from ir.schema import IRBatch, RelationEdge

class KnowledgeCompiler:
    def __init__(self, extractor: Any, graph_store: Any, vector_store: Any, resolver: Any) -> None:
        self.extractor = extractor
        self.graph_store = graph_store
        self.vector_store = vector_store
        self.resolver = resolver
        self.ontology = getattr(resolver, 'ontology', None)
        self.logger = logging.getLogger(__name__)
        self.stats = {"edges_processed": 0, "edges_dropped": 0, "max_context_usage": 0.0}
        
        # Canonical verbs allowed by the original ir/schema.py literal
        self.valid_verbs: Set[str] = {
            "causes", "depends_on", "used_in", "fixes", "contradicts", 
            "part_of", "similar_to", "implements", "prevents", 
            "mitigates", "increases", "decreases", "trades_off"
        }

    def compile_pre_extracted_batch(self, batch_data: Dict[str, Any], source: str = "cloud_dataset") -> IRBatch:
        """Injects cloud data by sanitizing IDs and filtering unsupported relations to match the strict schema."""
        # 1. Standardize IDs with canonical prefixes for the Causal Gatekeeper
        prefixed_data = self._ensure_batch_prefixes(batch_data)
        
        # 2. Scrub unsupported relation verbs to prevent Pydantic validation crashes
        if "relations" in prefixed_data:
            prefixed_data["relations"] = [
                rel for rel in prefixed_data["relations"] 
                if str(rel.get("relation", "")).lower() in self.valid_verbs
            ]
        
        try:
            # Enforce strict validation against the UNCHANGED IRBatch schema
            batch = IRBatch.model_validate(prefixed_data)
        except Exception as error:
            self.logger.error(f"Cloud JSON failed Schema Validation: {error}")
            return IRBatch()
            
        batch.metadata = {"usage_pct": 0.0, "is_danger": False, "token_estimate": 0}
        return self._process_and_commit_batch(batch, source, is_densify=False)

    def _ensure_batch_prefixes(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Aligns Cloud LLM IDs with the project's snake_case prefixing standard."""
        id_map = {}
        for key, prefix in [("concepts", "concept_"), ("patterns", "pattern_"), ("failures", "fail_")]:
            for item in data.get(key, []):
                old_id = item.get("id", "")
                if old_id and not old_id.startswith(prefix):
                    new_id = f"{prefix}{old_id}"
                    id_map[old_id] = new_id
                    item["id"] = new_id

        for rel in data.get("relations", []):
            rel["source"] = id_map.get(rel.get("source"), rel.get("source"))
            rel["target"] = id_map.get(rel.get("target"), rel.get("target"))
        return data

    def _process_and_commit_batch(self, batch: IRBatch, source: str, is_densify: bool) -> IRBatch:
        """Unified logic for resolving semantic identity and enforcing hardware physics."""
        resolved_batch = self.resolver.resolve_batch(batch)
        if not is_densify:
            nodes_batch = []
            qdrant_batch = []
            for node_list, node_type in [
                (resolved_batch.concepts, "concept"), 
                (resolved_batch.patterns, "pattern"), 
                (resolved_batch.failures, "failure")
            ]:
                for node in node_list:
                    meta = node.model_dump()
                    meta["source"] = source
                    nodes_batch.append((node.id, node_type, meta))
                    qdrant_batch.append((node.id, meta, node_type))
            
            if nodes_batch:
                self.graph_store.add_nodes_batch(nodes_batch)
                self.vector_store.upsert_nodes_batch(qdrant_batch)

        raw_edges = [edge.model_dump() for edge in resolved_batch.relations]
        # Robustly detect types using the actual node objects in the batch
        valid_edges_data = self.ontology.validate_edges(
            raw_edges, 
            resolved_batch.concepts, 
            resolved_batch.patterns, 
            resolved_batch.failures
        )
        
        self.stats["edges_processed"] += len(raw_edges)
        self.stats["edges_dropped"] += (len(raw_edges) - len(valid_edges_data))

        if valid_edges_data:
            relations_batch = [RelationEdge(**edge_data) for edge_data in valid_edges_data]
            self.graph_store.add_relations_batch(relations_batch)
        return batch

    def reset_stats(self) -> None:
        """Resets extraction telemetry."""
        self.stats = {"edges_processed": 0, "edges_dropped": 0, "max_context_usage": 0.0}

    def compile_chunk(self, text: str, source: str = "dataset", lexicon: str = "", is_densify: bool = False) -> IRBatch:
        """Standard pipeline for raw text chunks via the local extractor."""
        batch = self.extractor.extract(text, lexicon)
        return self._process_and_commit_batch(batch, source, is_densify)