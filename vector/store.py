from __future__ import annotations

from typing import Dict, List, Optional, Any
import numpy as np

from ir.schema import ConceptNode, PatternNode, FailureNode


# -----------------------------
# Embedding interface (pluggable)
# -----------------------------
class EmbeddingModel:
    """
    Abstract embedding interface.
    Replace with:
    - sentence-transformers
    - OpenAI embeddings
    - bge models (recommended locally)
    """

    def encode(self, text: str) -> List[float]:
        raise NotImplementedError


# -----------------------------
# Vector Store
# -----------------------------
class VectorStore:
    """
    Simple in-memory vector store (FAISS/Qdrant-ready design).
    """

    def __init__(self, embedding_model: EmbeddingModel):
        self.embedding_model = embedding_model

        # storage
        self.vectors: Dict[str, np.ndarray] = {}
        self.metadata: Dict[str, Dict[str, Any]] = {}

    # -----------------------------
    # Insert nodes
    # -----------------------------
    def add_concept(self, node: ConceptNode):
        self._add(node.id, node.name + " " + node.description, node.dict())

    def add_pattern(self, node: PatternNode):
        self._add(node.id, node.name + " " + node.problem + " " + node.solution, node.dict())

    def add_failure(self, node: FailureNode):
        text = node.name + " " + " ".join(node.symptoms + node.root_causes)
        self._add(node.id, text, node.dict())

    # -----------------------------
    # Core insertion
    # -----------------------------
    def _add(self, node_id: str, text: str, metadata: dict):
        embedding = np.array(self.embedding_model.encode(text), dtype=np.float32)

        self.vectors[node_id] = embedding
        self.metadata[node_id] = metadata

    # -----------------------------
    # Search
    # -----------------------------
    def search(self, query: str, top_k: int = 5) -> List[dict]:
        """
        Semantic similarity search over stored nodes.
        """

        query_vec = np.array(
            self.embedding_model.encode(query),
            dtype=np.float32
        )

        results = []

        for node_id, vec in self.vectors.items():
            score = self._cosine_similarity(query_vec, vec)

            results.append({
                "id": node_id,
                "score": float(score),
                "metadata": self.metadata[node_id]
            })

        results.sort(key=lambda x: x["score"], reverse=True)
        return results[:top_k]

    # -----------------------------
    # Utility
    # -----------------------------
    def _cosine_similarity(self, a: np.ndarray, b: np.ndarray) -> float:
        denom = (np.linalg.norm(a) * np.linalg.norm(b))
        if denom == 0:
            return 0.0
        return float(np.dot(a, b) / denom)

    # -----------------------------
    # Hybrid helper (IMPORTANT)
    # -----------------------------
    def semantic_expand(self, query: str, graph_store, top_k: int = 5):
        """
        Hybrid retrieval:
        1. vector search → seed nodes
        2. graph expansion → related reasoning context
        """

        seeds = self.search(query, top_k=top_k)

        expanded = {}

        for item in seeds:
            node_id = item["id"]
            expanded[node_id] = {
                "semantic_score": item["score"],
                "graph_context": graph_store.get_concept_context(node_id)
            }

        return expanded