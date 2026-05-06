"""
Interfaces with Qdrant for semantic retrieval with Consensus Boosting.
v5.1: Patched Null Payload crashes during batch retrieval.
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
        self.logger = logging.getLogger("QdrantStore")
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

    def _build_dense_content(self, metadata: Dict[str, Any], max_chars: int = 600) -> str:
        """Aggregates metadata fields into a searchable dense string.

        Truncates each content field to max_chars before joining to keep the
        total text within the embedding model's context window (mxbai-embed-large
        supports 512 tokens; 600 chars per field ~= 80-100 tokens each).
        """
        content_parts = [metadata.get('name', ''), metadata.get('description', '')]

        # Capture pattern/failure specific context for better semantic matching.
        # Only include the first rich-text field (problem/symptom) to avoid
        # duplicating body text for pattern nodes that store body in both
        # problem and solution fields.
        first_body_included = False
        for key in ['problem', 'solution', 'symptom', 'root_cause', 'fix']:
            val = metadata.get(key)
            if not val:
                continue
            val_str = str(val)[:max_chars]
            if key in ('problem', 'solution', 'symptom') and first_body_included:
                continue  # skip duplicate body fields for pattern/failure nodes
            content_parts.append(f"{key.replace('_', ' ').capitalize()}: {val_str}")
            if key in ('problem', 'solution', 'symptom'):
                first_body_included = True

        if isinstance(metadata.get('tradeoffs'), list):
            content_parts.append(f"Tradeoffs: {', '.join(metadata['tradeoffs'])[:200]}")

        return " | ".join([str(p).strip() for p in content_parts if p])[:1500]

    def upsert_nodes_batch(self, nodes_data: List[Tuple[str, Dict[str, Any], str]]) -> None:
        """Batch upserts nodes while enforcing Glossary Protection rules."""
        if not nodes_data: return

        q_mapping = {self._get_qdrant_id(n_id): (n_id, meta, n_type) for n_id, meta, n_type in nodes_data}
        q_ids = list(q_mapping.keys())

        # Bulk retrieve to check for existing protected glossary nodes
        existing_points = self.client.retrieve(collection_name=self.collection_name, ids=q_ids)
        
        # v5.1 Fix: Safely check if p.payload exists before calling .get()
        protected = {
            p.id for p in existing_points 
            if p.payload and p.payload.get("metadata", {}).get("source") == "glossary"
        }

        points = []
        valid_payloads = []
        texts_to_encode = []

        for q_id, (n_id, meta, n_type) in q_mapping.items():
            if q_id in protected and meta.get("source") != "glossary":
                continue
            
            valid_payloads.append((q_id, n_id, meta, n_type))
            texts_to_encode.append(self._build_dense_content(meta))

        if not texts_to_encode: return

        # This now triggers the massively faster GPU batching in embeddings.py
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
                        "importance": float(meta.get("importance", 0.5))
                    }
                )
            )

        self.client.upsert(collection_name=self.collection_name, points=points)

    def search(self, query: str, top_k: int = 12, apply_boosting: bool = True) -> List[Dict[str, Any]]:
        query_vector = self.embedding_model.encode(query)
        response = self.client.query_points(
            collection_name=self.collection_name,
            query=query_vector,
            limit=top_k
        )
        hits = []
        for r in response.points:
            score = r.score
            # v5.1 Fix: Ensure payload exists before accessing metadata
            meta = r.payload.get("metadata", {}) if r.payload else {}
            
            # ONLY apply multipliers if the flag is True
            if apply_boosting:
                if meta.get("source") == "glossary":
                    score *= 1.25 
                importance = float(r.payload.get("importance", 0.5) if r.payload else 0.5)
                score *= (1.0 + (importance * 0.5)) 
                
            hits.append({
                "id": r.payload.get("original_id", meta.get("id")) if r.payload else str(r.id), 
                "score": score, 
                "metadata": meta
            })
        return sorted(hits, key=lambda x: x["score"], reverse=True)

    def find_similar_nodes(
        self, node_id: str, top_k: int = 6, min_score: float = 0.85
    ) -> List[Dict[str, Any]]:
        """Returns nearest neighbors to node_id with cosine score >= min_score."""
        q_id = uuid.UUID(self._get_qdrant_id(node_id))
        try:
            response = self.client.query_points(
                collection_name=self.collection_name,
                query=q_id,
                limit=top_k + 1,
            )
        except Exception as e:
            self.logger.warning(f"find_similar_nodes failed for {node_id}: {e}")
            return []
        results = []
        for r in response.points:
            if r.payload is None:
                continue
            orig_id = r.payload.get("original_id", "")
            if orig_id == node_id or r.score < min_score:
                continue
            results.append({
                "id": orig_id,
                "score": r.score,
                "metadata": r.payload.get("metadata", {}),
            })
        return results

    def upsert_node(self, node_id: str, metadata: Dict[str, Any], node_type: str) -> None:
        """Legacy single-point upsert, maintained for internal canonicalization calls."""
        self.upsert_nodes_batch([(node_id, metadata, node_type)])