# FILE: graph/resolver.py
"""
Implements semantic entity resolution and canonicalization.
v3.9: Integrated OntologyValidator and expanded multi-type semantic merging.
"""
import logging
from typing import Dict, List, Any, Optional

from ir.schema import IRBatch, ConceptNode, RelationEdge
from vector.qdrant_store import QdrantVectorStore
from graph.ontology_validator import OntologyValidator


class ConceptResolver:
    def __init__(self, vector_store: QdrantVectorStore, semantic_threshold: float = 0.70) -> None:
        """
        Initializes the resolver with vector storage and the Causal Gatekeeper.
        """
        self.vector_store = vector_store
        self.threshold = semantic_threshold
        self.logger = logging.getLogger(__name__)
        
        # Instantiate the Ontology Validator for physics-based edge filtering
        self.ontology = OntologyValidator()

    def _normalize_prefix(self, node_id: str) -> str:
        """Canonicalizes inconsistent LLM prefixes (e.g., failure_ -> fail_)."""
        if node_id.startswith("failure_"):
            return node_id.replace("failure_", "fail_", 1)
        return node_id

    def resolve_batch(self, batch: IRBatch) -> IRBatch:
        """
        Processes a batch of extracted entities:
        1. Normalizes prefixes.
        2. Merges semantically identical Nodes (Concepts, Patterns, Failures).
        3. Updates relationship mappings.
        """
        id_map: Dict[str, str] = {}
        
        # 1. Resolve Concepts
        resolved_concepts: List[ConceptNode] = []
        for concept in batch.concepts:
            norm_id = self._normalize_prefix(concept.id)
            canonical_id = self._resolve_node(norm_id, concept.name, concept.description, "concept")
            id_map[concept.id] = canonical_id
            if canonical_id == norm_id:
                concept.id = norm_id
                resolved_concepts.append(concept)
        
        # 2. Resolve Patterns
        resolved_patterns = []
        for pattern in batch.patterns:
            norm_id = self._normalize_prefix(pattern.id)
            canonical_id = self._resolve_node(norm_id, pattern.name, pattern.problem, "pattern")
            id_map[pattern.id] = canonical_id
            if canonical_id == norm_id:
                pattern.id = norm_id
                resolved_patterns.append(pattern)

        # 3. Resolve Failures
        resolved_failures = []
        for failure in batch.failures:
            norm_id = self._normalize_prefix(failure.id)
            canonical_id = self._resolve_node(norm_id, failure.name, failure.root_cause, "failure")
            id_map[failure.id] = canonical_id
            if canonical_id == norm_id:
                failure.id = norm_id
                resolved_failures.append(failure)

        # 4. Map Relationship IDs based on resolved nodes
        for rel in batch.relations:
            rel.source = id_map.get(rel.source, self._normalize_prefix(rel.source))
            rel.target = id_map.get(rel.target, self._normalize_prefix(rel.target))

        # Update the batch with resolved/deduplicated lists
        batch.concepts = resolved_concepts
        batch.patterns = resolved_patterns
        batch.failures = resolved_failures
        
        return batch

    def _resolve_node(self, node_id: str, name: str, context_text: str, node_type: str) -> str:
        query = f"{name} {context_text}"
        # Set apply_boosting=False to get raw cosine similarity
        results = self.vector_store.search(query, top_k=1, apply_boosting=False)
        
        if results and results[0]["score"] >= self.threshold:
            match = results[0]
            self.logger.info(f"[RESOLVER] Merging {node_type} '{name}' -> Existing Node '{match['metadata'].get('name')}'")
            return match["id"]
        return node_id
    
    def resolve_concept(self, name: str, description: str) -> Optional[str]:
        """Resolves a concept against the vector database to find a semantic match for Canonicalization."""
        query = f"{name} {description}"
        results = self.vector_store.search(query, top_k=1, apply_boosting=False)
        
        if results and results[0]["score"] >= self.threshold:
            match_id = results[0]["id"]
            self.logger.info(f"[RESOLVER] Match found for '{name}' -> '{match_id}' (Score: {results[0]['score']:.2f})")
            return match_id
            
        return None