"""
Implements semantic entity resolution and canonicalization.
v5.1: Type-safe resolution, dynamic attribute extraction, and legacy code cleanup.
"""
import logging
from typing import Optional, Any

from vector.qdrant_store import QdrantVectorStore

class ConceptResolver:
    def __init__(self, vector_store: QdrantVectorStore, semantic_threshold: float = 0.90) -> None:
        """
        Initializes the resolver with vector storage.
        """
        self.vector_store = vector_store
        self.threshold = semantic_threshold
        self.logger = logging.getLogger("ConceptResolver")

    def resolve_node(self, node: Any) -> Optional[str]:
        """Resolves a node against the vector database for type-safe Canonicalization."""
        # 1. Safely determine node type
        node_type = getattr(node, "type", "pattern" if hasattr(node, "problem") else "unknown")
        
        # 2. Dynamically build the semantic query based on available Pydantic attributes
        query_parts = [getattr(node, "name", "")]
        for attr in ["description", "problem", "solution", "symptom", "root_cause"]:
            if hasattr(node, attr):
                query_parts.append(str(getattr(node, attr)))
                
        query = " ".join(p for p in query_parts if p).strip()
        
        # 3. Search top 3 to allow skipping type-mismatches that score high textually
        results = self.vector_store.search(query, top_k=3, apply_boosting=False)
        
        if not results:
            return None
            
        # 4. Enforce strict Type-Safety AND Semantic Threshold
        for match in results:
            # Account for Qdrant metadata structures
            match_type = match["metadata"].get("type", match["metadata"].get("_node_type"))
            
            if match["score"] >= self.threshold and match_type == node_type:
                match_id = match["id"]
                self.logger.info(f"[RESOLVER] Type-safe match found for '{node.name}' -> '{match_id}' (Score: {match['score']:.2f})")
                return match_id
                
        return None