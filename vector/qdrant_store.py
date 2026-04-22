"""
Persistent vector database using Qdrant with deterministic UUID mapping.
Manages semantic search and graph expansion using the Ollama-based embedding client.
"""

import uuid
from typing import List, Dict, Any, Optional

from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct

from ir.schema import ConceptNode, PatternNode, FailureNode
from vector.embeddings import OllamaEmbeddingModel


class VectorStorageError(Exception):
    """Exception for failures in the vector persistence layer."""
    pass


class QdrantVectorStore:
    def __init__(self, embedding_model: OllamaEmbeddingModel, storage_path: str = "./qdrant_data") -> None:
        self.embedding_model = embedding_model
        self.collection_name = "knowledge_nodes"
        self.client = QdrantClient(path=storage_path)
        self.namespace = uuid.NAMESPACE_OID
        self._initialize_collection()

    def _initialize_collection(self) -> None:
        try:
            collections = self.client.get_collections().collections
            if not any(c.name == self.collection_name for c in collections):
                # Sample encoding to determine vector dimension dynamically
                sample_vector = self.embedding_model.encode("initialization probe")
                self.client.create_collection(
                    collection_name=self.collection_name,
                    vectors_config=VectorParams(size=len(sample_vector), distance=Distance.COSINE),
                )
        except Exception as error:
            raise VectorStorageError(f"Qdrant collection initialization failed: {error}") from error

    def _get_stable_uuid(self, node_id: str) -> str:
        """Generates deterministic UUIDs from node IDs to maintain referential integrity."""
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
        content = f"{node.name} {node.description}"
        self._upsert_node(node.id, content, node.model_dump())

    def add_pattern(self, node: PatternNode) -> None:
        content = f"{node.name} {node.problem} {node.solution}"
        self._upsert_node(node.id, content, node.model_dump())

    def add_failure(self, node: FailureNode) -> None:
        content = f"{node.name} {' '.join(node.symptoms)} {' '.join(node.root_causes)}"
        self._upsert_node(node.id, content, node.model_dump())

    def search(self, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
        """Executes a semantic similarity search against indexed nodes."""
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

    def semantic_expand(self, query: str, graph_store: Any, top_k: int = 10) -> List[Dict[str, Any]]:
        """Expands a natural language query into multi-hop graph paths."""
        # Increased top_k from 3 to 10 to widen the vector retrieval net and prevent reasoning starvation
        hits = self.search(query=query, top_k=top_k)
        expanded_context = []
        
        for hit in hits:
            node_id = hit.get("id")
            node_data = graph_store.get_concept_context(node_id)
            
            if not node_data:
                continue
                
            # Depth 3 traversal for bridging asynchronous clock domain islands
            paths = graph_store.find_paths(node_id, max_depth=3)
            
            expanded_context.append({
                "entry_node": node_data.get("node", {}),
                "paths": paths,
                "score": hit.get("score", 0.0)
            })
            
        return expanded_context