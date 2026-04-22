from __future__ import annotations

from typing import Protocol, Optional, List, Dict, Any
import requests
import json


class LLMClient(Protocol):
    def generate(self, prompt: str) -> str:
        ...


class OllamaClient:
    """
    Works with local Ollama server using the /api/chat endpoint.
    Optimized for instruction‑tuned models (Qwen 3.5, Mistral, etc.).
    """

    def __init__(
        self,
        model: str = "qwen3.5:9b",
        host: str = "http://localhost:11434"
    ):
        self.model = model
        self.host = host

    def generate(self, prompt: str) -> str:
        url = f"{self.host}/api/chat"

        payload = {
            "model": self.model,
            "messages": [
                {"role": "user", "content": prompt}
            ],
            "stream": False,
            #"format": "json",          # Forces valid JSON output
            "options": {
                "temperature": 0.1,    # Low temperature for deterministic extraction
            }
        }

        try:
            response = requests.post(url, json=payload, timeout=1200)
            response.raise_for_status()
            data = response.json()

            # Ollama chat endpoint returns {"message": {"content": "..."}}
            content = data.get("message", {}).get("content", "")

            # Debug logging
            print(f"[OLLAMA] Response length: {len(content)} chars")
            if len(content) < 50:
                print(f"[OLLAMA] Short response: {repr(content)}")

            return content

        except requests.exceptions.RequestException as e:
            print(f"[OLLAMA ERROR] Request failed: {e}")
            if hasattr(e, 'response') and e.response:
                print(f"[OLLAMA ERROR] Response body: {e.response.text}")
            raise

# -----------------------------
# OpenAI-compatible Client
# -----------------------------
class OpenAICompatibleClient:
    """
    Works with:
    - OpenAI
    - vLLM server
    - Together.ai
    - other OpenAI-compatible APIs
    """

    def __init__(
        self,
        api_key: str,
        model: str = "gpt-4o-mini",
        base_url: str = "https://api.openai.com/v1"
    ):
        self.api_key = api_key
        self.model = model
        self.base_url = base_url

    def generate(self, prompt: str) -> str:
        url = f"{self.base_url}/chat/completions"

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }

        payload = {
            "model": self.model,
            "messages": [
                {"role": "user", "content": prompt}
            ],
            "temperature": 0.2
        }

        response = requests.post(url, headers=headers, json=payload)
        response.raise_for_status()

        data = response.json()
        return data["choices"][0]["message"]["content"]


# -----------------------------
# Simple factory helper
# -----------------------------
def get_llm(provider: str, **kwargs) -> LLMClient:
    if provider == "ollama":
        return OllamaClient(**kwargs)
    if provider == "openai":
        return OpenAICompatibleClient(**kwargs)
    raise ValueError(f"Unknown provider: {provider}")