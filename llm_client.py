"""
LLM provider abstraction for Knowledge Compiler v7.1.5.

Provides OllamaClient (local) and OpenAIClient (cloud) behind a shared
LLMClient protocol. CachedLLMClient wraps any inner client with a
SQLite-backed cache (graph/llm_cache.py). get_llm() is the factory entry
point used by main.py; set CACHE_ENABLED=false to bypass caching entirely.
"""
import json
import logging
import os
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional, Protocol

import requests


class LLMClient(Protocol):
    """Structural protocol satisfied by any client that implements generate()."""

    def generate(
        self,
        prompt: str,
        json_mode: bool = False,
        schema: Optional[Dict[str, Any]] = None,
    ) -> str: ...


class OllamaClient:
    """HTTP client for the local Ollama inference server.

    Automatically pulls missing models on first use. Uses temperature=0 and
    top_p=0.1 for deterministic, reproducible extractions.
    """

    def __init__(
        self,
        model: str,
        context_window: int = 4096,
        log_dir: Optional[str] = None,
    ) -> None:
        self.model = model
        self.context_window = context_window
        self.base_url = "http://localhost:11434"
        self.logger = logging.getLogger("OllamaClient")
        self.log_dir = log_dir
        if self.log_dir:
            os.makedirs(self.log_dir, exist_ok=True)
        self._ensure_model_exists()

    def _ensure_model_exists(self) -> None:
        """Checks local model availability and triggers a pull if missing."""
        try:
            resp = requests.get(f"{self.base_url}/api/tags", timeout=5)
            resp.raise_for_status()
            local_models = [m["name"] for m in resp.json().get("models", [])]
            if self.model in local_models or f"{self.model}:latest" in local_models:
                return

            print(f"[OLLAMA] Model '{self.model}' not found locally. Downloading…")
            pull = requests.post(
                f"{self.base_url}/api/pull",
                json={"name": self.model},
                stream=True,
                timeout=300,
            )
            for line in pull.iter_lines():
                if line:
                    status = json.loads(line)
                    if "status" in status and "completed" not in status["status"]:
                        print(f"\r[OLLAMA] {status['status']}…", end="", flush=True)
            print(f"\n[OLLAMA] Model '{self.model}' ready.")
        except Exception as err:
            self.logger.warning(f"Could not verify or pull model: {err}")

    def generate(
        self,
        prompt: str,
        json_mode: bool = False,
        schema: Optional[Dict[str, Any]] = None,
    ) -> str:
        """Sends a prompt to Ollama and returns the response text.

        json_mode=True forces the model to output valid JSON.
        schema (a JSON Schema dict) enables structured output via Ollama's
        native format constraint — more reliable than json_mode for complex schemas.
        """
        payload: Dict[str, Any] = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": 0.0,
                "top_p": 0.1,
                "num_ctx": self.context_window,
            },
        }
        if schema:
            payload["format"] = schema
        elif json_mode:
            payload["format"] = "json"

        t_start = time.perf_counter()
        try:
            response = requests.post(
                f"{self.base_url}/api/generate",
                json=payload,
                timeout=300,
            )
            response.raise_for_status()
            data = response.json()

            elapsed = time.perf_counter() - t_start
            prompt_tokens = data.get("prompt_eval_count", 0)
            gen_tokens = data.get("eval_count", 0)
            response_text = data.get("response", "")
            ctx_used = prompt_tokens + gen_tokens

            if self.log_dir:
                self._write_log(
                    prompt, response_text,
                    prompt_tokens, gen_tokens,
                    elapsed, self.context_window, ctx_used,
                )

            return response_text
        except Exception as err:
            raise RuntimeError(f"Ollama generation failed: {err}") from err

    def _write_log(
        self,
        prompt: str,
        response: str,
        p_tokens: int,
        g_tokens: int,
        elapsed: float,
        ctx_window: int,
        ctx_used: int,
    ) -> None:
        """Writes a timestamped prompt/response pair with performance metrics."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        log_file = os.path.join(self.log_dir, f"chat_{timestamp}.txt")
        ctx_pct = (ctx_used / ctx_window * 100) if ctx_window else 0
        tok_per_sec = g_tokens / elapsed if elapsed > 0 else 0
        try:
            with open(log_file, "w", encoding="utf-8") as f:
                f.write(
                    f"=== METRICS ===\n"
                    f"model        : {self.model}\n"
                    f"elapsed      : {elapsed:.2f}s\n"
                    f"prompt_tokens: {p_tokens}\n"
                    f"gen_tokens   : {g_tokens}\n"
                    f"ctx_used     : {ctx_used} / {ctx_window}  ({ctx_pct:.1f}%)\n"
                    f"tok/s        : {tok_per_sec:.1f}\n\n"
                )
                f.write(f"=== PROMPT ({p_tokens} tokens) ===\n{prompt}\n\n")
                f.write(f"=== RESPONSE ({g_tokens} tokens) ===\n{response}\n")
        except OSError as e:
            self.logger.warning(f"Failed to write LLM log: {e}")


class OpenAIClient:
    """OpenAI chat completions client, used when provider='openai'."""

    def __init__(self, model: str) -> None:
        from openai import OpenAI
        self.client = OpenAI()
        self.model = model

    def generate(
        self,
        prompt: str,
        json_mode: bool = False,
        schema: Optional[Dict[str, Any]] = None,
    ) -> str:
        kwargs: Dict[str, Any] = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.0,
        }
        if json_mode or schema:
            kwargs["response_format"] = {"type": "json_object"}
        try:
            response = self.client.chat.completions.create(**kwargs)
            return response.choices[0].message.content or ""
        except Exception as err:
            raise RuntimeError(f"OpenAI generation failed: {err}") from err


class CachedLLMClient:
    """Transparent cache wrapper around any LLMClient.

    On each generate() call:
      1. Derive a cache key from (model, prompt, params, prompts_version).
      2. Return cached response on hit (no network call).
      3. On miss: call inner client, store result, return it.

    Falls through to the inner client if the cache DB is unavailable.
    CACHE_ENABLED=false disables caching entirely (byte-identical to raw client).
    """

    def __init__(
        self,
        inner: LLMClient,
        cache_db_path: Path,
        enabled: bool = True,
        name: str = "default",
        prompts_path: Optional[Path] = None,
    ) -> None:
        self._inner = inner
        self._enabled = enabled
        self._name = name
        self._prompts_path = prompts_path or Path("domain_prompts.json")
        self._cache: Optional[Any] = None
        self._model: str = getattr(inner, "model", "unknown")
        if enabled:
            try:
                from graph.llm_cache import LLMCache, prompts_version as _pv
                self._cache = LLMCache(cache_db_path)
                self._pv_fn = _pv
            except Exception as e:
                logging.getLogger("CachedLLMClient").warning(
                    f"Cache unavailable, falling through: {e}"
                )

    def generate(
        self,
        prompt: str,
        json_mode: bool = False,
        schema: Optional[Dict[str, Any]] = None,
    ) -> str:
        if not self._enabled or self._cache is None:
            return self._inner.generate(prompt, json_mode=json_mode, schema=schema)

        from graph.llm_cache import LLMCache
        params = {"json_mode": json_mode, "schema": schema}
        pv = self._pv_fn(self._prompts_path)
        key = LLMCache.make_key(self._model, prompt, params, pv)

        cached = self._cache.lookup(key)
        if cached is not None:
            self._cache.record_hit(key)
            return cached

        response = self._inner.generate(prompt, json_mode=json_mode, schema=schema)
        try:
            self._cache.store(
                key, self._model, prompt, response,
                metadata={"json_mode": json_mode},
                call_type=self._name,
            )
        except Exception as e:
            logging.getLogger("CachedLLMClient").warning(f"Cache store failed: {e}")
        return response


def get_llm(
    provider: str,
    model: str,
    context_window: int = 4096,
    log_dir: Optional[str] = None,
    cache_db_path: Optional[Path] = None,
    cache_name: str = "default",
    prompts_path: Optional[Path] = None,
) -> LLMClient:
    """Factory that returns the appropriate LLM client for the given provider.

    When CACHE_ENABLED != 'false' (default), wraps the inner client in
    CachedLLMClient. Pass cache_db_path to override the default location
    (data/llm_cache.db). Pass cache_name to tag calls by type in stats.
    """
    if provider.lower() == "ollama":
        inner: LLMClient = OllamaClient(model=model, context_window=context_window, log_dir=log_dir)
    elif provider.lower() == "openai":
        inner = OpenAIClient(model=model)
    else:
        raise ValueError(f"Unsupported provider: '{provider}'. Valid options: ollama, openai.")

    cache_enabled = os.environ.get("CACHE_ENABLED", "true").lower() not in ("false", "0", "no")
    if not cache_enabled:
        return inner

    db_path = cache_db_path or Path("data/llm_cache.db")
    return CachedLLMClient(
        inner=inner,
        cache_db_path=db_path,
        enabled=True,
        name=cache_name,
        prompts_path=prompts_path or Path("domain_prompts.json"),
    )
