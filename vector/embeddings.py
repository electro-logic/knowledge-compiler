"""
Provides a wrapper for generating text embeddings using the Ollama local API.
Includes configurable timeouts and exponential backoff retry logic for robust ingestion.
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
        self.base_url = f"{base_url}/api/embeddings"
        self.timeout = timeout
        self.max_retries = max_retries
        self.logger = logging.getLogger(__name__)

    def encode(self, text: str) -> List[float]:
        """Generates an embedding vector for a single string with retry logic."""
        payload = {"model": self.model_name, "prompt": text}
        return self._request_with_retry(payload)

    def encode_batch(self, texts: List[str]) -> List[List[float]]:
        """Generates embeddings for a list of strings, utilizing a longer batch timeout."""
        results = []
        batch_timeout = self.timeout * 3  # Extended timeout for batch processing
        
        for text in texts:
            payload = {"model": self.model_name, "prompt": text}
            results.append(self._request_with_retry(payload, custom_timeout=batch_timeout))
            
        return results

    def _request_with_retry(self, payload: dict, custom_timeout: Optional[int] = None) -> List[float]:
        """Executes the POST request to Ollama with exponential backoff."""
        timeout = custom_timeout or self.timeout
        last_exception = None

        for attempt in range(self.max_retries):
            try:
                response = requests.post(
                    self.base_url,
                    json=payload,
                    timeout=timeout
                )
                response.raise_for_status()
                return response.json()["embedding"]
            
            except (requests.exceptions.RequestException, KeyError) as e:
                last_exception = e
                wait_time = 2 ** attempt  # Exponential backoff: 2s, 4s, 8s
                self.logger.warning(
                    f"Embedding attempt {attempt + 1} failed: {e}. Retrying in {wait_time}s..."
                )
                time.sleep(wait_time)

        self.logger.error(f"Failed to generate embedding after {self.max_retries} attempts.")
        raise last_exception or RuntimeError("Unknown error during embedding generation")