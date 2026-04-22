"""
Ollama-based embedding adapter using Qwen3-VL-2B.
Transitions the pipeline from local inference to the Ollama API for 2026-standard multimodal support.
"""
import requests
from typing import List

class OllamaEmbeddingModel:
    def __init__(self, model_name: str = "fervent_mcclintock/Qwen3-VL-Embedding-2B:Q8_0") -> None:
        """
        Initializes the embedding client.
        Default model selected for superior technical documentation retrieval and multimodal alignment.
        """
        self.model = model_name
        self.base_url = "http://localhost:11434/api/embed"

    def encode(self, text: str) -> List[float]:
        """
        Encodes a single string into a high-dimensional vector via Ollama.
        Supports 2026-standard context windows up to 256K.
        """
        try:
            response = requests.post(
                self.base_url,
                json={"model": self.model, "input": text},
                timeout=60
            )
            response.raise_for_status()
            data = response.json()
            # Ollama returns a list of embeddings in the 'embeddings' field
            embeddings = data.get("embeddings", [])
            return embeddings[0] if embeddings else []
        except Exception as error:
            raise RuntimeError(f"Ollama encoding failed: {error}") from error

    def encode_batch(self, texts: List[str]) -> List[List[float]]:
        """
        Encodes a batch of strings to maximize throughput.
        Useful for the parallel extraction pipeline[cite: 4, 108].
        """
        if not texts:
            return []
        try:
            response = requests.post(
                self.base_url,
                json={"model": self.model, "input": texts},
                timeout=180
            )
            response.raise_for_status()
            return response.json().get("embeddings", [])
        except Exception as error:
            raise RuntimeError(f"Ollama batch encoding failed: {error}") from error