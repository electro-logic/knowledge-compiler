"""
Persistent vector database using Qdrant (local disk mode).
Handles semantic search and hybrid graph expansion for knowledge retrieval.
"""

from typing import List, Dict, Any
from qdrant_client import QdrantClient
from qdrant_client.http.models import Distance, VectorParams, PointStruct

from ir.schema import ConceptNode, PatternNode, FailureNode
from vector.store import EmbeddingModel


class VectorStorageError(Exception):
    pass


class QdrantVectorStore:
    def __init__(self, embedding_model: EmbeddingModel, storage_path: str = "./qdrant_data"):
        self.embedding_model = embedding_model
        self.collection_name = "knowledge_nodes"
        self.client = QdrantClient(path=storage_path)
        self._initialize_collection()

    def _initialize_collection(self) -> None:
        try:
            collections = self.client.get_collections().collections
            collection_names = [collection.name for collection in collections]

            if self.collection_name not in collection_names:
                test_embedding = self.embedding_model.encode("test initialization")
                vector_size = len(test_embedding)

                self.client.create_collection(
                    collection_name=self.collection_name,
                    vectors_config=VectorParams(size=vector_size, distance=Distance.COSINE),
                )
        except Exception as error:
            raise VectorStorageError(f"Failed to initialize Qdrant collection: {error}") from error

    def _upsert_node(self, node_id: str, text_representation: str, metadata: dict) -> None:
        try:
            vector = self.embedding_model.encode(text_representation)
            point = PointStruct(
                id=node_id,
                vector=vector,
                payload=metadata
            )
            self.client.upsert(
                collection_name=self.collection_name,
                points=[point]
            )
        except Exception as error:
            raise VectorStorageError(f"Failed to upsert node {node_id} to Qdrant: {error}") from error

    def add_concept(self, node: ConceptNode) -> None:
        text_representation = f"{node.name} {node.description}"
        self._upsert_node(node.id, text_representation, node.model_dump())

    def add_pattern(self, node: PatternNode) -> None:
        text_representation = f"{node.name} {node.problem} {node.solution}"
        self._upsert_node(node.id, text_representation, node.model_dump())

    def add_failure(self, node: FailureNode) -> None:
        symptoms_text = " ".join(node.symptoms)
        causes_text = " ".join(node.root_causes)
        text_representation = f"{node.name} {symptoms_text} {causes_text}"
        self._upsert_node(node.id, text_representation, node.model_dump())

    def search(self, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
        try:
            query_vector = self.embedding_model.encode(query)
            search_results = self.client.search(
                collection_name=self.collection_name,
                query_vector=query_vector,
                limit=top_k
            )

            formatted_results = []
            for hit in search_results:
                formatted_results.append({
                    "id": str(hit.id),
                    "score": hit.score,
                    "metadata": hit.payload
                })

            return formatted_results
        except Exception as error:
            raise VectorStorageError(f"Failed to execute semantic search: {error}") from error

    def semantic_expand(self, query: str, graph_store: Any, top_k: int = 5) -> Dict[str, Any]:
        seeds = self.search(query, top_k=top_k)
        expanded_graph: Dict[str, Any] = {}

        for item in seeds:
            node_id = item["id"]
            try:
                graph_context = graph_store.get_concept_context(node_id)
                expanded_graph[node_id] = {
                    "semantic_score": item["score"],
                    "graph_context": graph_context
                }
            except Exception as error:
                print(f"Warning: Failed to expand graph context for {node_id}: {error}")
                expanded_graph[node_id] = {
                    "semantic_score": item["score"],
                    "graph_context": None
                }

        return expanded_graph