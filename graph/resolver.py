"""
Implements semantic entity resolution and canonicalization.
v3.6: Added ID prefix normalization and expanded domain-specific Causal Gatekeeper rules.
"""
import logging
from typing import Dict, List, Any, Optional
from ir.schema import IRBatch, ConceptNode, RelationEdge
from vector.qdrant_store import QdrantVectorStore

class ConceptResolver:
    def __init__(self, vector_store: QdrantVectorStore, semantic_threshold: float = 0.70) -> None:
        self.vector_store = vector_store
        self.threshold = semantic_threshold
        self.logger = logging.getLogger(__name__)

    def _normalize_prefix(self, node_id: str) -> str:
        """Canonicalizes inconsistent LLM prefixes (e.g., failure_ vs fail_)."""
        if node_id.startswith("failure_"):
            return node_id.replace("failure_", "fail_", 1)
        return node_id

    def resolve_batch(self, batch: IRBatch) -> IRBatch:
        """Processes a batch of extracted entities, merging similar concepts."""
        id_map: Dict[str, str] = {}
        
        resolved_concepts: List[ConceptNode] = []
        for concept in batch.concepts:
            norm_id = self._normalize_prefix(concept.id)
            canonical_id = self._resolve_node(norm_id, concept.name, concept.description, "concept")
            id_map[concept.id] = canonical_id
            if canonical_id == norm_id:
                concept.id = norm_id
                resolved_concepts.append(concept)
                
        for pattern in batch.patterns:
            norm_id = self._normalize_prefix(pattern.id)
            canonical_id = self._resolve_node(norm_id, pattern.name, pattern.problem, "pattern")
            id_map[pattern.id] = canonical_id
            pattern.id = norm_id
            
        for failure in batch.failures:
            norm_id = self._normalize_prefix(failure.id)
            canonical_id = self._resolve_node(norm_id, failure.name, failure.root_cause, "failure")
            id_map[failure.id] = canonical_id
            failure.id = norm_id

        resolved_relations: List[RelationEdge] = []
        for rel in batch.relations:
            rel.source = id_map.get(rel.source, self._normalize_prefix(rel.source))
            rel.target = id_map.get(rel.target, self._normalize_prefix(rel.target))
            
            if self._is_logical_relation(rel):
                resolved_relations.append(rel)

        batch.concepts = resolved_concepts
        batch.relations = resolved_relations
        return batch

    def _resolve_node(self, node_id: str, name: str, description: str, node_type: str) -> str:
        query = f"{name} {description}"
        results = self.vector_store.search(query, top_k=1)
        if results and results[0]["score"] >= self.threshold:
            match = results[0]
            self.logger.info(f"[RESOLVER] Merging '{name}' -> Existing Node '{match['metadata'].get('name')}'")
            return match["id"]
        return node_id

    def _is_logical_relation(self, edge: RelationEdge) -> bool:
        """Enforces causal integrity rules to prevent 'Hallucinated Edges'."""
        
        # Rule 1: Metastability is an outcome, not a root cause
        forbidden_inversions = {
            "concept_metastability": ["causes"],
            "fail_metastability": ["causes"]
        }
        if edge.source in forbidden_inversions and edge.relation in forbidden_inversions[edge.source]:
            print(f"  [DEBUG] Dropping inverted causal relation: [{edge.source}] --{edge.relation}--> [{edge.target}]")
            return False

        # Rule 2: Synchronizers and FIFOs PREVENT/FIX issues, they do not CAUSE them
        if edge.relation == "causes" and any(keyword in edge.source for keyword in ["synchronizer", "fifo", "pipelining", "clock_enable"]):
            if any(bad_target in edge.target for bad_target in ["metastability", "violation", "data_loss", "skew"]):
                print(f"  [DEBUG] Dropping illogical relation: [{edge.source}] prevents/fixes [{edge.target}], it does not cause it.")
                return False

        return True