"""
Implements semantic and lexical deduplication logic for the Knowledge Graph.
Uses a multi-stage approach to resolve entity mentions to canonical nodes.
"""

from typing import Optional, List, Dict, Any, Set

class ConceptResolver:
    def __init__(
        self, 
        vector_store: Any, 
        semantic_threshold: float = 0.90,
        lexical_weight: float = 0.3
    ) -> None:
        self.vector_store = vector_store
        self.semantic_threshold = semantic_threshold
        self.lexical_weight = lexical_weight

    def _jaccard_similarity(self, str1: str, str2: str) -> float:
        """
        Calculates lexical overlap between two strings.
        """
        set1 = set(str1.lower().split())
        set2 = set(str2.lower().split())
        intersection = len(set1.intersection(set2))
        union = len(set1.union(set2))
        return intersection / union if union > 0 else 0.0

    def resolve(self, new_node: Any) -> Optional[str]:
        """
        Attempts to resolve a new node to an existing node ID.
        Returns the ID of the existing node if found, otherwise None.
        """
        # Stage 1: Vector-based candidate retrieval
        # Aligning with QdrantVectorStore signature
        candidates = self.vector_store.search(
            query=new_node.name, 
            top_k=5
        )
        
        if not candidates:
            return None

        best_match_id = None
        highest_score = 0.0

        for candidate in candidates:
            # Safely handle Qdrant dictionary returns
            semantic_score = candidate.get("score", 0.0)
            
            # Re-implementing the score threshold check here
            if semantic_score < 0.70:
                continue
                
            metadata = candidate.get("metadata", {})
            lexical_score = self._jaccard_similarity(new_node.name, metadata.get("name", ""))
            
            # Weighted Hybrid Score calculation
            hybrid_score = (semantic_score * (1 - self.lexical_weight)) + (lexical_score * self.lexical_weight)

            # Stage 3: Domain Isolation Check
            new_domain = set(new_node.domain or [])
            cand_domain = set(metadata.get("domain", []) or [])
            domain_overlap = len(new_domain.intersection(cand_domain)) > 0 if new_domain and cand_domain else True

            if hybrid_score > highest_score and hybrid_score >= self.semantic_threshold and domain_overlap:
                highest_score = hybrid_score
                best_match_id = candidate.get("id")

        if best_match_id:
            print(f"    [RESOLVER] Merging '{new_node.name}' -> Existing Node ({highest_score:.2f} score)")
            
        return best_match_id