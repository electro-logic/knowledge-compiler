"""
Handles LLM provider logic and client instantiation.
Includes automatic model retrieval, toggleable JSON modes, and Context Window Logging.
"""
import json
import logging
import requests
from typing import Any, Dict, Protocol, Optional

class LLMClient(Protocol):
    def generate(self, prompt: str, json_mode: bool = True, schema: Optional[Dict[str, Any]] = None) -> str:
        ...

class OllamaClient:
    def __init__(self, model: str) -> None:
        self.model = model
        self.base_url = "http://localhost:11434"
        self.logger = logging.getLogger("OllamaClient")
        self._ensure_model_exists()

    def _ensure_model_exists(self) -> None:
        """Checks if the model is available locally; pulls it from Ollama registry if missing."""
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
            print(f"[WARNING] Could not verify/pull model automatically: {error}")

    def generate(self, prompt: str, json_mode: bool = True, schema: Optional[Dict[str, Any]] = None) -> str:
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": 0.0,
                "top_p": 0.1
            }
        }

        # Enforce strict schema constraints if provided, otherwise fallback to standard JSON mode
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
            return response.json().get("response", "")
        except Exception as error:
            raise RuntimeError(f"Ollama generation failed: {error}") from error


class OpenAIClient:
    def __init__(self, model: str) -> None:
        from openai import OpenAI
        self.client = OpenAI()
        self.model = model

def generate(self, prompt: str, json_mode: bool = True, schema: Optional[Dict[str, Any]] = None) -> str:
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": 0.0,
                "top_p": 0.1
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
            
            # --- CONTEXT WINDOW LOGGER ---
            prompt_tokens = data.get("prompt_eval_count", 0)
            gen_tokens = data.get("eval_count", 0)
            total_tokens = prompt_tokens + gen_tokens
            
            # Log the exact token usage to the console
            print(f"    [LLM STATS] Prompt: {prompt_tokens} tokens | Generated: {gen_tokens} tokens | Total Context: {total_tokens} tokens")
            # -----------------------------
            
            return data.get("response", "")
        except Exception as error:
            raise RuntimeError(f"Ollama generation failed: {error}") from error


def get_llm(provider: str, model: str) -> LLMClient:
    """Factory function to retrieve the appropriate LLM client."""
    if provider.lower() == "ollama":
        return OllamaClient(model=model)
    if provider.lower() == "openai":
        return OpenAIClient(model=model)
    raise ValueError(f"Unsupported provider: {provider}")