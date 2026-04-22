"""
Semantic embedding adapter for the BAAI/bge-small model.
Provides normalized vector embeddings for nodes and suppresses upstream architecture warnings.
"""

import os
import logging
from typing import List
from sentence_transformers import SentenceTransformer

# Suppress Transformers/Accelerate warnings
os.environ["TRANSFORMERS_VERBOSITY"] = "error"
logging.getLogger("transformers.modeling_utils").setLevel(logging.ERROR)

class BGEEmbeddingModel:
    def __init__(self, model_name: str = "BAAI/bge-large-en-v1.5") -> None:
        self.model = SentenceTransformer(model_name)

    def encode(self, text: str) -> List[float]:
        try:
            embeddings = self.model.encode(text, normalize_embeddings=True)
            return embeddings.tolist()
        except Exception as error:
            raise RuntimeError(f"Failed to encode text: {error}") from error

    def encode_batch(self, texts: List[str]) -> List[List[float]]:
        if not texts:
            return []
            
        try:
            embeddings = self.model.encode(texts, normalize_embeddings=True)
            return embeddings.tolist()
        except Exception as error:
            raise RuntimeError(f"Failed to encode batch texts: {error}") from error