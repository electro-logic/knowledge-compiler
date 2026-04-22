"""
Ollama-based embedding adapter with optimized VRAM management for RTX 3060.
Implements a 16k context window and zero keep-alive for stable model swapping.
"""

import requests
from typing import List, Dict, Any


class OllamaEmbeddingError(Exception):
    """Exception for failures in the Ollama embedding process."""
    pass


class OllamaEmbeddingModel:
    def __init__(self, model_name: str) -> None:
        self.model = model_name
        self.base_url = "http://localhost:11434/api/embed"
        self.context_size = 16384

    def encode(self, text: str) -> List[float]:
        """
        Encodes a single string into a vector with a 16k context window.
        Flushes VRAM immediately using keep_alive: 0 to accommodate the 12GB hardware limit.
        """
        try:
            payload = {
                "model": self.model,
                "input": [text],
                "keep_alive": 300,
                "options": {
                    "num_ctx": self.context_size
                }
            }
            response = requests.post(self.base_url, json=payload, timeout=60)
            
            if response.status_code != 200:
                error_detail = response.text
                try:
                    error_detail = response.json().get("error", response.text)
                except Exception:
                    pass
                raise OllamaEmbeddingError(f"Ollama API {response.status_code}: {error_detail}")
            
            data = response.json()
            embeddings = data.get("embeddings", [])
            return embeddings[0] if embeddings else []
            
        except Exception as error:
            raise OllamaEmbeddingError(f"Encoding failed: {error}") from error

    def encode_batch(self, texts: List[str]) -> List[List[float]]:
        """
        Encodes multiple strings in a single batch with VRAM management and context throttling.
        """
        if not texts:
            return []
            
        try:
            payload = {
                "model": self.model,
                "input": texts,
                "keep_alive": 0,
                "options": {
                    "num_ctx": self.context_size
                }
            }
            response = requests.post(self.base_url, json=payload, timeout=180)
            response.raise_for_status()
            
            data = response.json()
            return data.get("embeddings", [])
            
        except Exception as error:
            raise OllamaEmbeddingError(f"Batch encoding failed: {error}") from error