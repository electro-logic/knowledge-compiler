"""
Ollama-based embedding client with VRAM-optimized context and keep-alive settings.
Ensures stable multi-model swapping on limited hardware by enforcing an 8k context limit.
"""

import requests
from typing import List, Dict, Any


class OllamaEmbeddingError(Exception):
    """Exception raised for failures within the Ollama embedding API."""
    pass


class OllamaEmbeddingModel:
    def __init__(self, model_name: str) -> None:
        self.model = model_name
        self.base_url = "http://localhost:11434/api/embed"
        self.context_size = 4096

    def encode(self, text: str) -> List[float]:
        """
        Encodes a single text input into a high-dimensional vector.
        Utilizes a 5-minute keep-alive to maintain model warmth while managing VRAM.
        """
        try:
            payload = {
                "model": self.model,
                "input": [text],
                "keep_alive": "5m",
                "options": {
                    "num_ctx": self.context_size
                }
            }
            response = requests.post(self.base_url, json=payload, timeout=60)
            
            if response.status_code != 200:
                error_detail = response.text
                try:
                    error_detail = response.json().get("error", response.text)
                except (ValueError, KeyError):
                    pass
                raise OllamaEmbeddingError(f"Ollama API {response.status_code}: {error_detail}")
            
            data = response.json()
            embeddings = data.get("embeddings", [])
            return embeddings[0] if embeddings else []
            
        except requests.exceptions.RequestException as error:
            raise OllamaEmbeddingError(f"Network failure during embedding: {error}") from error
        except Exception as error:
            raise OllamaEmbeddingError(f"Unexpected encoding failure: {error}") from error

    def encode_batch(self, texts: List[str]) -> List[List[float]]:
        """
        Processes multiple text inputs in a single request for optimized throughput.
        """
        if not texts:
            return []
            
        try:
            payload = {
                "model": self.model,
                "input": texts,
                "keep_alive": "5m",
                "options": {
                    "num_ctx": self.context_size
                }
            }
            response = requests.post(self.base_url, json=payload, timeout=180)
            response.raise_for_status()
            
            data = response.json()
            return data.get("embeddings", [])
            
        except requests.exceptions.RequestException as error:
            raise OllamaEmbeddingError(f"Network failure during batch embedding: {error}") from error
        except Exception as error:
            raise OllamaEmbeddingError(f"Unexpected batch encoding failure: {error}") from error