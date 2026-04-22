"""
Interfaces with the Qdrant vector database for semantic retrieval and context expansion.
Refined in v3.1 to include 'Failure-First Weighting' for improved diagnostic reasoning.
"""

import logging
from typing import Any, List, Dict, Optional
from qdrant_client import QdrantClient
from qdrant_client.http import models
from vector.embeddings import OllamaEmbeddingModel


class QdrantVectorStore:
    def __init__(
        self, 
        embedding_model: OllamaEmbeddingModel, 
        storage_path: str = "./qdrant_data",
        collection_name: str = "knowledge_graph"
    ) -> None:
        self.embedding_model = embedding_model
        self.collection_name = collection_name
        self.client = QdrantClient(path=storage_path)
        self.logger = logging.getLogger(__name__)
        self._ensure_collection()

    def _ensure_collection(self) -> None:
        """Initializes the Qdrant collection if it does not exist."""
        collections = self.client.get_collections().collections
        exists = any(c.name == self.collection_name for c in collections)
        
        if not exists:
            self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=models.VectorParams(size=4096, distance=models.Distance.COSINE)
            )

    def upsert_node(self, node_id: str, metadata: Dict[str, Any], node_type: str) -> None:
        """Indexes a node's semantic content into the vector store."""
        content = f"{metadata.get('name', '')} {metadata.get('description', '')}"
        vector = self.embedding_model.encode(content)
        
        self.client.upsert(
            collection_name=self.collection_name,
            points=[
                models.PointStruct(
                    id=node_id,
                    vector=vector,
                    payload={"metadata": metadata, "type": node_type}
                )
            ]
        )

    def search(self, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
        """Performs a standard semantic search across all indexed nodes."""
        query_vector = self.embedding_model.encode(query)
        results = self.client.search(
            collection_name=self.collection_name,
            query_vector=query_vector,
            limit=top_k
        )
        return [{"id": r.id, "score": r.score, "metadata": r.payload["metadata"]} for r in results]

    def semantic_expand(self, query: str, top_k: int = 10, failure_weight: float = 1.3) -> List[Dict[str, Any]]:
        """
        Retrieves semantically relevant nodes and their local graph neighborhoods.
        Implements Failure-First Weighting to prioritize diagnostic data in engineering queries.
        """
        query_vector = self.embedding_model.encode(query)
        raw_results = self.client.search(
            collection_name=self.collection_name,
            query_vector=query_vector,
            limit=top_k
        )

        # 1. Apply Failure-First Weighting
        # Failure nodes are prioritized as they often represent the root intent of engineering queries.
        processed_hits = []
        for hit in raw_results:
            score = hit.score
            node_type = hit.payload.get("type", "concept")
            
            if node_type == "failure":
                score *= failure_weight
                
            processed_hits.append({
                "id": hit.id,
                "score": score,
                "type": node_type,
                "metadata": hit.payload.get("metadata", {})
            })

        # Re-sort based on boosted scores
        sorted_hits = sorted(processed_hits, key=lambda x: x["score"], reverse=True)

        # 2. Graph Context Expansion
        # We must import the store here to avoid circular dependencies if necessary, 
        # or assume it's injected via the compiler/reasoner flow.
        from graph.sqlite_store import SQLiteGraphStore
        db = SQLiteGraphStore()
        
        expanded_context = []
        for hit in sorted_hits:
            context = db.get_concept_context(hit["id"])
            if context:
                expanded_context.append(context)
        
        return expanded_context