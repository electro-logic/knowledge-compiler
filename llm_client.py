"""
Handles LLM provider logic and client instantiation.
Provides configurable context window limits to strictly manage VRAM consumption.
"""
import json
import logging
import requests
from typing import Any, Dict, Protocol, Optional

class LLMClient(Protocol):
    def generate(self, prompt: str, json_mode: bool = True, schema: Optional[Dict[str, Any]] = None) -> str:
        ...

class OllamaClient:
    def __init__(self, model: str, context_window: int = 4096) -> None:
        self.model = model
        self.context_window = context_window
        self.base_url = "http://localhost:11434"
        self.logger = logging.getLogger("OllamaClient")
        self._ensure_model_exists()

    def _ensure_model_exists(self) -> None:
        try:
            check_response = requests.get(f"{self.base_url}/api/tags", timeout=5)
            if check_response.status_code != 200:
                return
                
            local_models = [m["name"] for m in check_response.json().get("models", [])]
            if self.model in local_models or f"{self.model}:latest" in local_models:
                return

            print(f"[OLLAMA] Model '{self.model}' not found. Downloading...")
            pull_response = requests.post(
                f"{self.base_url}/api/pull",
                json={"name": self.model},
                stream=True,
                timeout=300
            )
            for line in pull_response.iter_lines():
                if line:
                    status = json.loads(line)
                    if "status" in status and "completed" not in status["status"]:
                        print(f"\r[OLLAMA] {status['status']}...", end="", flush=True)
            print(f"\n[OLLAMA] Model '{self.model}' successfully downloaded.")
        except Exception as error:
            print(f"[WARNING] Could not verify or pull model automatically: {error}")

    def generate(self, prompt: str, json_mode: bool = True, schema: Optional[Dict[str, Any]] = None) -> str:
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": 0.0,
                "top_p": 0.1,
                "num_ctx": self.context_window
            }
        }

        if schema:
            payload["format"] = schema
        elif json_mode:
            payload["format"] = "json"

        try:
            response = requests.post(
                f"{self.base_url}/api/generate",
                json=payload,
                timeout=300 
            )
            response.raise_for_status()
            data = response.json()
            
            prompt_tokens = data.get("prompt_eval_count", 0)
            gen_tokens = data.get("eval_count", 0)
            total_tokens = prompt_tokens + gen_tokens
            
            print(f"    [LLM STATS] Prompt: {prompt_tokens} tokens | Generated: {gen_tokens} tokens | Total Context: {total_tokens} tokens")
            
            return data.get("response", "")
        except Exception as error:
            raise RuntimeError(f"Ollama generation failed: {error}") from error

class OpenAIClient:
    def __init__(self, model: str) -> None:
        from openai import OpenAI
        self.client = OpenAI()
        self.model = model

    def generate(self, prompt: str, json_mode: bool = True, schema: Optional[Dict[str, Any]] = None) -> str:
        kwargs = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.0
        }
        
        if json_mode or schema:
            kwargs["response_format"] = {"type": "json_object"}
            
        try:
            response = self.client.chat.completions.create(**kwargs)
            return response.choices[0].message.content or ""
        except Exception as error:
            raise RuntimeError(f"OpenAI generation failed: {error}") from error

def get_llm(provider: str, model: str, context_window: int = 4096) -> LLMClient:
    if provider.lower() == "ollama":
        return OllamaClient(model=model, context_window=context_window)
    if provider.lower() == "openai":
        return OpenAIClient(model=model)
    raise ValueError(f"Unsupported provider: {provider}")