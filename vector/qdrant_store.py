"""
Persistent vector database using Qdrant with local disk persistence.
Ensures ID compatibility via deterministic UUID mapping and provides semantic retrieval.
"""

import uuid
from typing import List, Dict, Any, Optional

from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct

from ir.schema import ConceptNode, PatternNode, FailureNode
from vector.embeddings import BGEEmbeddingModel


class VectorStorageError(Exception):
    """Base exception for vector storage failures."""
    pass


class QdrantVectorStore:
    def __init__(self, embedding_model: BGEEmbeddingModel, storage_path: str = "./qdrant_data") -> None:
        self.embedding_model = embedding_model
        self.collection_name = "knowledge_nodes"
        self.client = QdrantClient(path=storage_path)
        self.namespace = uuid.NAMESPACE_OID
        self._initialize_collection()

    def _initialize_collection(self) -> None:
        try:
            collections = self.client.get_collections().collections
            if not any(c.name == self.collection_name for c in collections):
                vector_size = len(self.embedding_model.encode("initialization check"))
                self.client.create_collection(
                    collection_name=self.collection_name,
                    vectors_config=VectorParams(size=vector_size, distance=Distance.COSINE),
                )
        except Exception as error:
            raise VectorStorageError(f"Qdrant collection initialization failed: {error}") from error

    def _get_stable_uuid(self, node_id: str) -> str:
        """Converts arbitrary string IDs into valid, deterministic UUIDs for Qdrant compatibility."""
        return str(uuid.uuid5(self.namespace, node_id))

    def _upsert_node(self, node_id: str, text: str, metadata: Dict[str, Any]) -> None:
        try:
            vector = self.embedding_model.encode(text)
            point_id = self._get_stable_uuid(node_id)
            
            self.client.upsert(
                collection_name=self.collection_name,
                points=[
                    PointStruct(
                        id=point_id,
                        vector=vector,
                        payload=metadata
                    )
                ]
            )
        except Exception as error:
            raise VectorStorageError(f"Failed to upsert node {node_id}: {error}") from error

    def add_concept(self, node: ConceptNode) -> None:
        text = f"{node.name} {node.description}"
        self._upsert_node(node.id, text, node.model_dump())

    def add_pattern(self, node: PatternNode) -> None:
        text = f"{node.name} {node.problem} {node.solution}"
        self._upsert_node(node.id, text, node.model_dump())

    def add_failure(self, node: FailureNode) -> None:
        text = f"{node.name} {' '.join(node.symptoms)} {' '.join(node.root_causes)}"
        self._upsert_node(node.id, text, node.model_dump())

    def search(self, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
        """Performs semantic similarity search using modern Qdrant query API."""
        try:
            query_vector = self.embedding_model.encode(query)
            
            response = self.client.query_points(
                collection_name=self.collection_name,
                query=query_vector,
                limit=top_k,
                with_payload=True
            )

            return [
                {
                    "id": hit.payload.get("id", str(hit.id)) if hit.payload else str(hit.id),
                    "score": hit.score,
                    "metadata": hit.payload or {}
                }
                for hit in response.points
            ]
        except Exception as error:
            raise VectorStorageError(f"Semantic search failed: {error}") from error

    def semantic_expand(self, query: str, graph_store: Any, top_k: int = 3) -> List[Dict[str, Any]]:
        # 1. Search for entry-point nodes (FIXED KWARGS)
        hits = self.search(query=query, top_k=top_k)
        
        expanded_context = []
        for hit in hits:
            node_id = hit.get("id")
            node_data = graph_store.get_concept_context(node_id)
            
            # Skip if no node data was found
            if not node_data:
                continue
                
            # 2. Extract multi-hop reasoning paths
            paths = graph_store.find_paths(node_id, max_depth=2)
            
            expanded_context.append({
                "entry_node": node_data.get("node", {}),
                "paths": paths,
                "score": hit.get("score", 0.0)
            })
            
        return expanded_context