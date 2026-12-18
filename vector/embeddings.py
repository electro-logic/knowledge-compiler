"""
Provides a wrapper for generating text embeddings using the Ollama local API.
v5.1: Upgraded to /api/embed for true GPU batching, eliminating HTTP loop bottlenecks.
v7.1.5: Optional SQLite embedding cache via graph.llm_cache.LLMCache (controlled by
        CACHE_ENABLED env var, defaults on). Vectors stored as BLOB (float32 bytes).
"""

import os
import time
import logging
import requests
from pathlib import Path
from typing import List, Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from graph.llm_cache import LLMCache


class OllamaEmbeddingModel:
    def __init__(
        self,
        model_name: str = "nomic-embed-text",
        base_url: str = "http://localhost:11434",
        timeout: int = 120,
        max_retries: int = 3,
        cache_db_path: Optional[Path] = None,
    ) -> None:
        self.model_name = model_name
        self.base_url = base_url.rstrip('/')
        self.timeout = timeout
        self.max_retries = max_retries
        self.logger = logging.getLogger("OllamaEmbedding")
        self._cache: Optional["LLMCache"] = None
        cache_enabled = os.environ.get("CACHE_ENABLED", "true").lower() not in ("false", "0", "no")
        if cache_enabled:
            try:
                from graph.llm_cache import LLMCache
                db = cache_db_path or Path("data/llm_cache.db")
                self._cache = LLMCache(db)
            except Exception as e:
                self.logger.warning(f"Embedding cache unavailable: {e}")

    def encode(self, text: str) -> List[float]:
        """Generates an embedding vector for a single string using the modern embed endpoint."""
        if self._cache is not None:
            from graph.llm_cache import LLMCache
            key = LLMCache.make_embedding_key(self.model_name, text)
            cached = self._cache.lookup_embedding(key)
            if cached is not None:
                return cached
            vector = self._embed_single_network(text)
            try:
                self._cache.store_embedding(key, self.model_name, text, vector)
            except Exception:
                pass
            return vector

        return self._embed_single_network(text)

    def _embed_single_network(self, text: str) -> List[float]:
        """Single-string network embed (no cache). Subclasses override the endpoint."""
        payload = {"model": self.model_name, "input": text}
        response = self._request_with_retry(f"{self.base_url}/api/embed", payload)
        return response.get("embeddings", [[]])[0]

    def encode_batch(self, texts: List[str], batch_size: int = 100) -> List[List[float]]:
        """Generates embeddings for a list of strings using safely paginated GPU batching."""
        if not texts:
            return []

        safe_texts = [t if t.strip() else "." for t in texts]

        if self._cache is not None:
            from graph.llm_cache import LLMCache
            results: List[Optional[List[float]]] = [None] * len(safe_texts)
            uncached_indices = []
            for i, text in enumerate(safe_texts):
                key = LLMCache.make_embedding_key(self.model_name, text)
                cached = self._cache.lookup_embedding(key)
                if cached is not None:
                    results[i] = cached
                else:
                    uncached_indices.append(i)

            if uncached_indices:
                uncached_texts = [safe_texts[i] for i in uncached_indices]
                fetched = self._fetch_batch(uncached_texts, batch_size)
                for j, i in enumerate(uncached_indices):
                    vec = fetched[j] if j < len(fetched) else [0.0] * 1024
                    results[i] = vec
                    key = LLMCache.make_embedding_key(self.model_name, safe_texts[i])
                    try:
                        self._cache.store_embedding(key, self.model_name, safe_texts[i], vec)
                    except Exception:
                        pass

            return [r or ([0.0] * 1024) for r in results]

        return self._fetch_batch(safe_texts, batch_size)

    def _fetch_batch(self, safe_texts: List[str], batch_size: int) -> List[List[float]]:
        """Network-level batch fetch without cache (GPU batching with sequential fallback)."""
        all_embeddings: List[List[float]] = []
        batch_timeout = self.timeout * 3
        try:
            for i in range(0, len(safe_texts), batch_size):
                chunk = safe_texts[i:i + batch_size]
                payload = {"model": self.model_name, "input": chunk}
                response = self._request_with_retry(
                    f"{self.base_url}/api/embed", payload, custom_timeout=batch_timeout
                )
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

    def _request_with_retry(self, endpoint: str, payload: dict, custom_timeout: Optional[int] = None) -> dict:  # noqa: E301
        return _request_with_retry_impl(self, endpoint, payload, custom_timeout)


class OpenAICompatEmbeddingModel(OllamaEmbeddingModel):
    """Embeddings via a local OpenAI-compatible server (LM Studio).

    Same public surface and SQLite vector cache as OllamaEmbeddingModel;
    only the network layer differs (/v1/embeddings, {"data":[{"embedding"}]}
    response shape). No legacy-endpoint fallback: retries then raises.
    Cache keys include the served model id, so switching runtimes never
    mixes vectors from different embedders.
    """

    # Known Ollama-era model names → LM Studio catalog ids.
    NAME_ALIASES = {
        "mxbai-embed-large": "text-embedding-mxbai-embed-large-v1",
        "nomic-embed-text": "text-embedding-nomic-embed-text-v1.5",
    }

    def __init__(
        self,
        model_name: str = "text-embedding-mxbai-embed-large-v1",
        base_url: Optional[str] = None,
        timeout: int = 120,
        max_retries: int = 3,
        cache_db_path: Optional[Path] = None,
    ) -> None:
        resolved = self.NAME_ALIASES.get(model_name, model_name)
        base = base_url or os.environ.get(
            "KC_EMBED_BASE_URL",
            os.environ.get("KC_LLM_BASE_URL", "http://localhost:1234"),
        )
        super().__init__(
            model_name=resolved, base_url=base,
            timeout=timeout, max_retries=max_retries, cache_db_path=cache_db_path,
        )
        self.logger = logging.getLogger("OpenAICompatEmbedding")
        if resolved != model_name:
            self.logger.info("Embedding model alias: '%s' → '%s'", model_name, resolved)

    def _embed_single_network(self, text: str) -> List[float]:
        return self._fetch_batch([text], batch_size=1)[0]

    def _fetch_batch(self, safe_texts: List[str], batch_size: int) -> List[List[float]]:
        all_embeddings: List[List[float]] = []
        batch_timeout = self.timeout * 3
        for i in range(0, len(safe_texts), batch_size):
            chunk = safe_texts[i:i + batch_size]
            payload = {"model": self.model_name, "input": chunk}
            response = self._request_with_retry(
                f"{self.base_url}/v1/embeddings", payload, custom_timeout=batch_timeout
            )
            served = response.get("model")
            if served and served != self.model_name:
                # LM Studio answers a request for a model that isn't loaded as
                # an embedder with whichever embedder IS loaded, silently.
                raise RuntimeError(
                    f"Embedding server answered with '{served}' but '{self.model_name}' was "
                    f"requested. Load the requested model as an embedding model "
                    f"(check `lms ps`) or set KC_EMBEDDING_MODEL to '{served}'."
                )
            data = sorted(response.get("data", []), key=lambda d: d.get("index", 0))
            all_embeddings.extend(d.get("embedding", []) for d in data)
        return all_embeddings


def get_embedding_model(model_name: str, **kwargs) -> OllamaEmbeddingModel:
    """Provider-aware factory. KC_EMBED_PROVIDER (or KC_LLM_PROVIDER) set to
    'lmstudio'/'openai-compat' returns the OpenAI-compatible client; default
    remains Ollama. Mirrors llm_client.get_llm()'s env-override contract."""
    provider = os.environ.get(
        "KC_EMBED_PROVIDER", os.environ.get("KC_LLM_PROVIDER", "ollama")
    ).lower()
    if provider in ("lmstudio", "openai-compat", "openai_compat"):
        return OpenAICompatEmbeddingModel(model_name=model_name, **kwargs)
    return OllamaEmbeddingModel(model_name=model_name, **kwargs)


def _request_with_retry_impl(self, endpoint: str, payload: dict, custom_timeout: Optional[int] = None) -> dict:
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