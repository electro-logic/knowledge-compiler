"""
Interfaces with the Qdrant vector database for semantic retrieval and context expansion.
v3.4: Implements Dense Vector Indexing for rich attributes (symptoms, solutions, etc.) and valid UUID generation.
"""

import uuid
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
            self.logger.info(f"Detecting embedding dimensions for {self.embedding_model.model_name}...")
            dummy_vector = self.embedding_model.encode("dimension check")
            dim_size = len(dummy_vector)
            self.logger.info(f"Set vector dimension size to: {dim_size}")

            self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=models.VectorParams(size=dim_size, distance=models.Distance.COSINE)
            )

    def _get_qdrant_id(self, node_id: str) -> str:
        """Converts any string ID into a valid, deterministic UUID."""
        return str(uuid.uuid5(uuid.NAMESPACE_DNS, node_id))

    def upsert_node(self, node_id: str, metadata: Dict[str, Any], node_type: str) -> None:
        qdrant_id = self._get_qdrant_id(node_id)
        
        # --- ABSOLUTE GLOSSARY PRIORITY CHECK ---
        existing = self.client.retrieve(collection_name=self.collection_name, ids=[qdrant_id])
        if existing:
            existing_source = existing[0].payload.get("metadata", {}).get("source")
            if existing_source == "glossary" and metadata.get("source") != "glossary":
                return # Protect the glossary embedding

        """Indexes a node's semantic content into the vector store using Dense Indexing."""
        # v3.4: Dense Vector Indexing
        content_parts = [metadata.get('name', ''), metadata.get('description', '')]
        
        # Aggregate Pattern specific fields
        if metadata.get('problem'): 
            content_parts.append(f"Problem: {metadata['problem']}")
        if metadata.get('solution'): 
            content_parts.append(f"Solution: {metadata['solution']}")
        if metadata.get('tradeoffs'):
            tradeoffs = metadata['tradeoffs']
            if isinstance(tradeoffs, list):
                content_parts.append(f"Tradeoffs: {', '.join(tradeoffs)}")
                
        # Aggregate Failure specific fields
        if metadata.get('symptom'): 
            content_parts.append(f"Symptom: {metadata['symptom']}")
        if metadata.get('root_cause'): 
            content_parts.append(f"Root Cause: {metadata['root_cause']}")
        if metadata.get('fix'): 
            content_parts.append(f"Fix: {metadata['fix']}")
        
        # Combine all parts into a single dense string
        dense_content = " | ".join([str(p).strip() for p in content_parts if p])
        vector = self.embedding_model.encode(dense_content)
        
        self.client.upsert(
            collection_name=self.collection_name,
            points=[
                models.PointStruct(
                    id=self._get_qdrant_id(node_id),
                    vector=vector,
                    payload={
                        "metadata": metadata, 
                        "type": node_type,
                        "original_id": node_id
                    }
                )
            ]
        )

    def search(self, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
        """Performs a standard semantic search across all indexed nodes."""
        query_vector = self.embedding_model.encode(query)
        
        response = self.client.query_points(
            collection_name=self.collection_name,
            query=query_vector,
            limit=top_k
        )
        
        return [{
            "id": r.payload.get("original_id", r.payload.get("metadata", {}).get("id")), 
            "score": r.score, 
            "metadata": r.payload["metadata"]
        } for r in response.points]

    def semantic_expand(self, query: str, graph_store: Any, top_k: int = 10, failure_weight: float = 1.3) -> List[Dict[str, Any]]:
        """
        Retrieves semantically relevant nodes and their local graph neighborhoods.
        """
        query_vector = self.embedding_model.encode(query)
        
        response = self.client.query_points(
            collection_name=self.collection_name,
            query=query_vector,
            limit=top_k
        )

        processed_hits = []
        for hit in response.points:
            score = hit.score
            node_type = hit.payload.get("type", "concept")
            original_id = hit.payload.get("original_id", hit.payload.get("metadata", {}).get("id"))
            source_tag = hit.payload.get("metadata", {}).get("source")
            
            # Apply Domain Weightings
            if node_type == "failure":
                score *= failure_weight
            
            # THE GLOSSARY MULTIPLIER: Prioritize core definitions
            if source_tag == "glossary":
                score *= 1.5 
                
            processed_hits.append({
                "id": original_id,
                "score": score,
                "type": node_type,
                "metadata": hit.payload.get("metadata", {})
            })

        sorted_hits = sorted(processed_hits, key=lambda x: x["score"], reverse=True)

        # FIXED: Removed the hardcoded SQLiteGraphStore instantiation. 
        # We now use the graph_store passed into the function.
        expanded_context = []
        for hit in sorted_hits:
            context = graph_store.get_concept_context(hit["id"])
            if context:
                expanded_context.append(context)
        
        return expanded_context