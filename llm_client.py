"""
Handles LLM provider logic and client instantiation.
Includes automatic model retrieval (pulling) for Ollama providers.
"""

import json
import requests
from typing import Any, Dict, Protocol, Optional


class LLMClient(Protocol):
    def generate(self, prompt: str) -> str:
        ...


class OllamaClient:
    def __init__(self, model: str) -> None:
        self.model = model
        self.base_url = "http://localhost:11434"
        self._ensure_model_exists()

    def _ensure_model_exists(self) -> None:
        """Checks if the model is available locally; pulls it from Ollama registry if missing."""
        try:
            check_response = requests.get(f"{self.base_url}/api/tags")
            if check_response.status_code != 200:
                return

            local_models = [m["name"] for m in check_response.json().get("models", [])]
            if self.model in local_models or f"{self.model}:latest" in local_models:
                return

            print(f"[OLLAMA] Model '{self.model}' not found. Downloading...")
            pull_response = requests.post(
                f"{self.base_url}/api/pull",
                json={"name": self.model},
                stream=True
            )
            
            for line in pull_response.iter_lines():
                if line:
                    status = json.loads(line)
                    if "status" in status and "completed" not in status["status"]:
                        print(f"\r[OLLAMA] {status['status']}...", end="", flush=True)
            
            print(f"\n[OLLAMA] Model '{self.model}' successfully downloaded.")
            
        except Exception as error:
            print(f"[WARNING] Could not verify/pull model automatically: {error}")

    def generate(self, prompt: str) -> str:
        try:
            response = requests.post(
                f"{self.base_url}/api/generate",
                json={
                    "model": self.model,
                    "prompt": prompt,
                    "stream": False,
                    "format": "json"
                },
                timeout=60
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

    def generate(self, prompt: str) -> str:
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
                response_format={"type": "json_object"}
            )
            return response.choices[0].message.content or ""
        except Exception as error:
            raise RuntimeError(f"OpenAI generation failed: {error}") from error


def get_llm(provider: str, model: str) -> LLMClient:
    """Factory function to retrieve the appropriate LLM client."""
    if provider.lower() == "ollama":
        return OllamaClient(model=model)
    if provider.lower() == "openai":
        return OpenAIClient(model=model)
    raise ValueError(f"Unsupported provider: {provider}")