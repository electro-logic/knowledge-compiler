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

    def encode_batch(self, texts: List[str], batch_size: int = 100) -> List[List[float]]:
        """Generates embeddings for a list of strings using safely paginated GPU batching."""
        if not texts:
            return []
            
        # THE FIX: Use a literal period "." instead of a space " " to bypass Ollama's whitespace trimmer
        safe_texts = [t if t.strip() else "." for t in texts]
        
        all_embeddings = []
        batch_timeout = self.timeout * 3 
        
        try:
            # 1. Attempt native GPU batching
            for i in range(0, len(safe_texts), batch_size):
                chunk = safe_texts[i:i + batch_size]
                payload = {"model": self.model_name, "input": chunk}
                
                response = self._request_with_retry(f"{self.base_url}/api/embed", payload, custom_timeout=batch_timeout)
                all_embeddings.extend(response.get("embeddings", []))
                
            return all_embeddings
            
        except Exception as e:
            self.logger.warning(f"Native array batching rejected. Falling back to legacy API: {e}")
            return self._sequential_encode_batch(safe_texts, batch_timeout)

    def _sequential_encode_batch(self, texts: List[str], batch_timeout: int) -> List[List[float]]:
        """Bulletproof fallback using the legacy /api/embeddings endpoint."""
        results = []
        for text in texts:
            # Send payload to the legacy endpoint using "prompt" instead of "input"
            payload = {"model": self.model_name, "prompt": text}
            res = self._request_with_retry(f"{self.base_url}/api/embeddings", payload, custom_timeout=batch_timeout)
            
            # Legacy endpoint returns a flat 'embedding' list
            embeds = res.get("embedding", [])
            if embeds:
                results.append(embeds)
            else:
                # If it completely fails, return a zero-vector so the pipeline doesn't crash
                results.append([0.0] * 1024) 
                
        return results

    def _request_with_retry(self, endpoint: str, payload: dict, custom_timeout: Optional[int] = None) -> dict:
        """Executes the POST request to Ollama with exponential backoff and deep error logging."""
        timeout = custom_timeout or self.timeout
        last_exception = None

        for attempt in range(self.max_retries):
            try:
                response = requests.post(endpoint, json=payload, timeout=timeout)
                
                # THE DEBUGGER: If Ollama rejects it, print its exact explanation!
                if response.status_code >= 400:
                    self.logger.error(f"\n[DEBUG] API rejected payload! Status: {response.status_code}")
                    self.logger.error(f"[DEBUG] Ollama's Explanation: {response.text}")
                    # Print the first 200 characters of what we tried to send
                    if "input" in payload:
                        self.logger.error(f"[DEBUG] Payload sent (first 200 chars): {str(payload['input'])[:200]}\n")
                        
                response.raise_for_status()
                return response.json()
            
            except (requests.exceptions.RequestException, KeyError) as e:
                last_exception = e
                wait_time = 2 ** attempt
                self.logger.warning(f"API Error on {endpoint}: {repr(e)}")
                self.logger.warning(f"Embedding API attempt {attempt + 1} failed. Retrying in {wait_time}s...")
                time.sleep(wait_time)

        self.logger.error(f"Failed to communicate with Ollama after {self.max_retries} attempts.")
        raise last_exception or RuntimeError("Unknown error during embedding generation")