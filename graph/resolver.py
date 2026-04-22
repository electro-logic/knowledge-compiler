"""
Implements semantic entity resolution and canonicalization.
v3.2: Unified resolve_batch method to fix AttributeError and sync relationships.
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

    def resolve_batch(self, batch: IRBatch) -> IRBatch:
        """
        Processes a batch of extracted entities, merging similar concepts and 
        re-mapping relationships to canonical IDs.
        """
        # Map to track Old ID -> Canonical ID for relationship fixing
        id_map: Dict[str, str] = {}

        # 1. Resolve Concepts
        resolved_concepts: List[ConceptNode] = []
        for concept in batch.concepts:
            canonical_id = self._resolve_node(concept.id, concept.name, concept.description, "concept")
            id_map[concept.id] = canonical_id
            
            # Only add to the return list if it's a new canonical concept
            # (In a real system, we might merge descriptions here)
            if canonical_id == concept.id:
                resolved_concepts.append(concept)

        # 2. Resolve Patterns & Failures (Similar logic, mapping IDs)
        for pattern in batch.patterns:
            canonical_id = self._resolve_node(pattern.id, pattern.name, pattern.problem, "pattern")
            id_map[pattern.id] = canonical_id

        for failure in batch.failures:
            canonical_id = self._resolve_node(failure.id, failure.name, failure.root_cause, "failure")
            id_map[failure.id] = canonical_id

        # 3. Fix Relationships
        # Ensure edges point to the newly resolved canonical IDs
        resolved_relations: List[RelationEdge] = []
        for rel in batch.relations:
            rel.source = id_map.get(rel.source, rel.source)
            rel.target = id_map.get(rel.target, rel.target)
            
            # Point 1: Causal Gatekeeper
            # Validates that the relationship is logically sound before allowing it
            if self._is_logical_relation(rel):
                resolved_relations.append(rel)

        batch.concepts = resolved_concepts
        batch.relations = resolved_relations
        return batch

    def _resolve_node(self, node_id: str, name: str, description: str, node_type: str) -> str:
        """Checks the vector store for a semantic match above the threshold."""
        query = f"{name} {description}"
        results = self.vector_store.search(query, top_k=1)

        if results and results[0]["score"] >= self.threshold:
            match = results[0]
            self.logger.info(f"[RESOLVER] Merging '{name}' -> Existing Node '{match['metadata'].get('name')}' ({match['score']:.2f} score)")
            return match["id"]
        
        return node_id

    def _is_logical_relation(self, edge: RelationEdge) -> bool:
        """
        Enforces causal integrity rules to prevent 'Hallucinated Edges'.
        v3.2: Updated to permit new domain-specific verbs like 'prevents' and 'mitigates'.
        """
        # Example Rule: Metastability is a symptom, it doesn't cause timing violations.
        # It is caused BY timing violations.
        forbidden_inversions = {
            "concept_metastability": ["causes"],
            "fail_metastability": ["causes"]
        }

        if edge.source in forbidden_inversions:
            if edge.relation in forbidden_inversions[edge.source]:
                print(f"  [DEBUG] Dropping inverted causal relation: [{edge.source}] --{edge.relation}--> [{edge.target}]")
                return False
        
        return True