"""
Provides a wrapper for generating text embeddings using the Ollama local API.
v5.1: Upgraded to /api/embed for true GPU batching, eliminating HTTP loop bottlenecks.
"""

import time
import logging
import requests
from typing import List, Optional

class OllamaEmbeddingModel:
    def __init__(
        self, 
        model_name: str = "nomic-embed-text", 
        base_url: str = "http://localhost:11434",
        timeout: int = 120,
        max_retries: int = 3
    ) -> None:
        self.model_name = model_name
        self.base_url = base_url.rstrip('/')
        self.timeout = timeout
        self.max_retries = max_retries
        self.logger = logging.getLogger("OllamaEmbedding")

    def encode(self, text: str) -> List[float]:
        """Generates an embedding vector for a single string using the modern embed endpoint."""
        payload = {"model": self.model_name, "input": text}
        response = self._request_with_retry(f"{self.base_url}/api/embed", payload)
        # /api/embed returns an 'embeddings' array of arrays
        return response.get("embeddings", [[]])[0]

    def encode_batch(self, texts: List[str]) -> List[List[float]]:
        """Generates embeddings for a list of strings using true GPU batching."""
        if not texts:
            return []
            
        batch_timeout = self.timeout * 3  # Extended timeout for massive batches
        payload = {"model": self.model_name, "input": texts}
        
        try:
            # Attempt modern batch endpoint
            response = self._request_with_retry(f"{self.base_url}/api/embed", payload, custom_timeout=batch_timeout)
            return response.get("embeddings", [])
        except Exception as e:
            self.logger.warning(f"Batch embed failed, falling back to sequential legacy API: {e}")
            return self._legacy_encode_batch(texts, batch_timeout)

    def _legacy_encode_batch(self, texts: List[str], batch_timeout: int) -> List[List[float]]:
        """Fallback for older Ollama versions that only support /api/embeddings."""
        results = []
        for text in texts:
            payload = {"model": self.model_name, "prompt": text}
            res = self._request_with_retry(f"{self.base_url}/api/embeddings", payload, custom_timeout=batch_timeout)
            results.append(res.get("embedding", []))
        return results

    def _request_with_retry(self, endpoint: str, payload: dict, custom_timeout: Optional[int] = None) -> dict:
        """Executes the POST request to Ollama with exponential backoff."""
        timeout = custom_timeout or self.timeout
        last_exception = None

        for attempt in range(self.max_retries):
            try:
                response = requests.post(endpoint, json=payload, timeout=timeout)
                response.raise_for_status()
                return response.json()
            
            except (requests.exceptions.RequestException, KeyError) as e:
                last_exception = e
                wait_time = 2 ** attempt  # Exponential backoff: 1s, 2s, 4s
                self.logger.warning(
                    f"Embedding API attempt {attempt + 1} failed. Retrying in {wait_time}s..."
                )
                time.sleep(wait_time)

        self.logger.error(f"Failed to communicate with Ollama after {self.max_retries} attempts.")
        raise last_exception or RuntimeError("Unknown error during embedding generation")