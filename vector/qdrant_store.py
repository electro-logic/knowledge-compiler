"""
Persistent vector database using Qdrant (local disk mode).
Handles semantic search and hybrid graph expansion for knowledge retrieval.
"""

from typing import List, Dict, Any
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct

from ir.schema import ConceptNode, PatternNode, FailureNode
from vector.embeddings import BGEEmbeddingModel


class VectorStorageError(Exception):
    """Custom exception for vector store operations."""
    pass


class QdrantVectorStore:
    def __init__(self, embedding_model: BGEEmbeddingModel, storage_path: str = "./qdrant_data"):
        self.embedding_model = embedding_model
        self.collection_name = "knowledge_nodes"
        # Local disk persistence
        self.client = QdrantClient(path=storage_path)
        self._initialize_collection()

    def _initialize_collection(self) -> None:
        try:
            collections = self.client.get_collections().collections
            exists = any(c.name == self.collection_name for c in collections)

            if not exists:
                # Get dimension from model
                sample_vec = self.embedding_model.encode("dim check")
                vector_size = len(sample_vec)

                self.client.create_collection(
                    collection_name=self.collection_name,
                    vectors_config=VectorParams(size=vector_size, distance=Distance.COSINE),
                )
        except Exception as error:
            raise VectorStorageError(f"Failed to initialize Qdrant: {error}") from error

    def _upsert_node(self, node_id: str, text_representation: str, metadata: dict) -> None:
        try:
            vector = self.embedding_model.encode(text_representation)
            self.client.upsert(
                collection_name=self.collection_name,
                points=[
                    PointStruct(
                        id=node_id,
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
        """
        Executes semantic search. 
        Uses the 'query_points' method which is the modern standard for QdrantClient.
        """
        try:
            query_vector = self.embedding_model.encode(query)
            
            # Using query_points is more robust in newer Qdrant versions
            hits = self.client.query_points(
                collection_name=self.collection_name,
                query=query_vector,
                limit=top_k
            ).points

            return [
                {
                    "id": str(hit.id),
                    "score": hit.score,
                    "metadata": hit.payload
                }
                for hit in hits
            ]
        except Exception as error:
            # Fallback to legacy search if query_points isn't supported by your local version
            try:
                hits = self.client.search(
                    collection_name=self.collection_name,
                    query_vector=query_vector,
                    limit=top_k
                )
                return [{"id": str(h.id), "score": h.score, "metadata": h.payload} for h in hits]
            except:
                raise VectorStorageError(f"Semantic search failed: {error}") from error

    def semantic_expand(self, query: str, graph_store: Any, top_k: int = 5) -> Dict[str, Any]:
        seeds = self.search(query, top_k=top_k)
        expanded = {}

        for item in seeds:
            node_id = item["id"]
            expanded[node_id] = {
                "semantic_score": item["score"],
                "graph_context": graph_store.get_concept_context(node_id)
            }
        return expanded