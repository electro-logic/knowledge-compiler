"""
Implements semantic and lexical deduplication logic for the Knowledge Graph.
Uses a multi-stage approach to resolve entity mentions to canonical nodes.
"""

from typing import Optional, List, Dict, Any, Set
import numpy as np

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
        Equation: $J(A, B) = \\frac{|A \\cap B|}{|A \\cup B|}$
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
        candidates = self.vector_store.search(
            text=new_node.name, 
            limit=5, 
            score_threshold=0.70
        )
        
        if not candidates:
            return None

        best_match_id = None
        highest_score = 0.0

        for candidate in candidates:
            # Stage 2: Multi-metric pairwise scoring
            semantic_score = candidate.score
            lexical_score = self._jaccard_similarity(new_node.name, candidate.payload.get("name", ""))
            
            # Weighted Hybrid Score calculation
            # $Score = (Semantic \\times (1 - w)) + (Lexical \\times w)$
            hybrid_score = (semantic_score * (1 - self.lexical_weight)) + (lexical_score * self.lexical_weight)

            # Stage 3: Domain Isolation Check
            # Prevents merging concepts across different domains (e.g., FPGA vs Software)
            new_domain = set(new_node.domain or [])
            cand_domain = set(candidate.payload.get("domain", []) or [])
            domain_overlap = len(new_domain.intersection(cand_domain)) > 0 if new_domain and cand_domain else True

            if hybrid_score > highest_score and hybrid_score >= self.semantic_threshold and domain_overlap:
                highest_score = hybrid_score
                best_match_id = candidate.id

        if best_match_id:
            print(f"    [RESOLVER] Merging '{new_node.name}' -> Existing Node ({highest_score:.2f} score)")
            
        return best_match_id