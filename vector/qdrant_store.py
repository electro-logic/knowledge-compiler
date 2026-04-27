# FILE: vector/qdrant_store.py
"""
Interfaces with Qdrant for semantic retrieval with Consensus Boosting.
v4.3: Implemented Weighted Discovery Scoring and Glossary Prioritization.
"""
import uuid
import logging
from typing import Any, List, Dict, Tuple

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
        """Initializes the Qdrant collection with cosine distance metric."""
        collections = self.client.get_collections().collections
        exists = any(c.name == self.collection_name for c in collections)
        
        if not exists:
            dummy_vector = self.embedding_model.encode("dimension check")
            dim_size = len(dummy_vector)
            
            self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=models.VectorParams(size=dim_size, distance=models.Distance.COSINE)
            )

    def _get_qdrant_id(self, node_id: str) -> str:
        """Generates a deterministic UUID for node stability across rebuilds."""
        return str(uuid.uuid5(uuid.NAMESPACE_DNS, node_id))

    def _build_dense_content(self, metadata: Dict[str, Any]) -> str:
        """Aggregates metadata fields into a searchable dense string."""
        content_parts = [metadata.get('name', ''), metadata.get('description', '')]
        
        # Capture pattern/failure specific context for better semantic matching
        for key in ['problem', 'solution', 'symptom', 'root_cause', 'fix']:
            if metadata.get(key):
                content_parts.append(f"{key.replace('_', ' ').capitalize()}: {metadata[key]}")
        
        if isinstance(metadata.get('tradeoffs'), list):
            content_parts.append(f"Tradeoffs: {', '.join(metadata['tradeoffs'])}")
            
        return " | ".join([str(p).strip() for p in content_parts if p])

    def upsert_nodes_batch(self, nodes_data: List[Tuple[str, Dict[str, Any], str]]) -> None:
        """Batch upserts nodes while enforcing Glossary Protection rules."""
        if not nodes_data: return

        q_mapping = {self._get_qdrant_id(n_id): (n_id, meta, n_type) for n_id, meta, n_type in nodes_data}
        q_ids = list(q_mapping.keys())

        # Bulk retrieve to check for existing protected glossary nodes
        existing_points = self.client.retrieve(collection_name=self.collection_name, ids=q_ids)
        protected = {p.id for p in existing_points if p.payload.get("metadata", {}).get("source") == "glossary"}

        points = []
        valid_payloads = []
        texts_to_encode = []

        for q_id, (n_id, meta, n_type) in q_mapping.items():
            if q_id in protected and meta.get("source") != "glossary":
                continue
            
            valid_payloads.append((q_id, n_id, meta, n_type))
            texts_to_encode.append(self._build_dense_content(meta))

        if not texts_to_encode: return

        vectors = self.embedding_model.encode_batch(texts_to_encode)

        for (q_id, n_id, meta, n_type), vector in zip(valid_payloads, vectors):
            points.append(
                models.PointStruct(
                    id=q_id,
                    vector=vector,
                    payload={
                        "metadata": meta, 
                        "type": n_type,
                        "original_id": n_id,
                        # Store importance for search-time boosting
                        "importance": float(meta.get("importance", 0.5))
                    }
                )
            )

        self.client.upsert(collection_name=self.collection_name, points=points)

    def search(self, query: str, top_k: int = 12) -> List[Dict[str, Any]]:
        """
        v4.3: Performs semantic search with importance-based boosting.
        Favors nodes with higher importance scores and Glossary origins.
        """
        query_vector = self.embedding_model.encode(query)
        
        # Use Qdrant Discovery scoring to blend semantic similarity with importance
        response = self.client.query_points(
            collection_name=self.collection_name,
            query=query_vector,
            limit=top_k
        )
        
        hits = []
        for r in response.points:
            score = r.score
            meta = r.payload.get("metadata", {})
            
            # CONSENSUS BOOSTING: Apply multipliers to the semantic score
            if meta.get("source") == "glossary":
                score *= 1.25 # Favor human-verified definitions
            
            # Factor in the extraction importance (0.0 to 1.0)
            importance = float(r.payload.get("importance", 0.5))
            score *= (1.0 + (importance * 0.5)) 

            hits.append({
                "id": r.payload.get("original_id", meta.get("id")), 
                "score": score, 
                "metadata": meta
            })
            
        return sorted(hits, key=lambda x: x["score"], reverse=True)

    def upsert_node(self, node_id: str, metadata: Dict[str, Any], node_type: str) -> None:
        """Legacy single-point upsert, maintained for internal canonicalization calls."""
        self.upsert_nodes_batch([(node_id, metadata, node_type)])