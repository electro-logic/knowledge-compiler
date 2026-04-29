"""
LLM provider abstraction for Knowledge Compiler v6.7.

Provides OllamaClient (local) and OpenAIClient (cloud) behind a shared
LLMClient protocol. get_llm() is the factory entry point used by main.py
and web_ui.py. Both clients default to temperature=0 for deterministic output.

# TODO(v6.8): Add response streaming support so the web UI can show tokens
# as they arrive rather than waiting for the full synthesis to complete.
"""
import json
import logging
import os
import time
from datetime import datetime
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


def get_llm(
    provider: str,
    model: str,
    context_window: int = 4096,
    log_dir: Optional[str] = None,
) -> LLMClient:
    """Factory that returns the appropriate LLM client for the given provider."""
    if provider.lower() == "ollama":
        return OllamaClient(model=model, context_window=context_window, log_dir=log_dir)
    if provider.lower() == "openai":
        return OpenAIClient(model=model)
    raise ValueError(f"Unsupported provider: '{provider}'. Valid options: ollama, openai.")
