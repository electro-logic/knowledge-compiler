from typing import Optional
from vector.store import VectorStore
from ir.schema import ConceptNode

class ConceptResolver:
    """
    Resolves duplicate concepts during graph compilation.
    Utilizes strict cosine similarity thresholds to prevent false merges of related concepts.
    """

    def __init__(self, vector_store: VectorStore, semantic_threshold: float = 0.93):
        self.vector_store = vector_store
        self.semantic_threshold = semantic_threshold

    def resolve(self, concept: ConceptNode) -> Optional[str]:
        """
        Evaluates incoming concept against existing vector store nodes.
        Returns matching concept ID if semantic threshold is breached, else None.
        """
        if not concept.name or not concept.description:
            raise ValueError("ConceptNode must contain valid name and description for resolution.")

        query_text = f"{concept.name} {concept.description}"
        search_results = self.vector_store.search(query=query_text, top_k=1)

        if not search_results:
            return None

        top_match = search_results[0]
        match_score = float(top_match.get("score", 0.0))

        if match_score >= self.semantic_threshold:
            return str(top_match["id"])

        return None