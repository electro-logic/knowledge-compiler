"""
Handles LLM provider logic and client instantiation.
v5.3: Defaulted to natural language (json_mode=False) to resolve reasoning format errors.
"""
import os
import json
import logging
import requests
from datetime import datetime
from typing import Any, Dict, Protocol, Optional

class LLMClient(Protocol):
    def generate(self, prompt: str, json_mode: bool = False, schema: Optional[Dict[str, Any]] = None) -> str:
        ...

class OllamaClient:
    def __init__(self, model: str, context_window: int = 4096, log_dir: Optional[str] = None) -> None:
        self.model = model
        self.context_window = context_window
        self.base_url = "http://localhost:11434"
        self.logger = logging.getLogger("OllamaClient")
        self.log_dir = log_dir
        if self.log_dir:
            os.makedirs(self.log_dir, exist_ok=True)
        self._ensure_model_exists()

    def _ensure_model_exists(self) -> None:
        """Verifies local model availability or triggers a pull from the registry [cite: 161-162]."""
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
            print(f"\n[OLLAMA] Model '{self.model}' successfully downloaded[cite: 164].")
        except Exception as error:
            print(f"[WARNING] Could not verify or pull model automatically: {error}")

    def generate(self, prompt: str, json_mode: bool = False, schema: Optional[Dict[str, Any]] = None) -> str:
        """Generates a response from Ollama. Now defaults to natural language[cite: 165]."""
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
        
        # Only force JSON if explicitly requested or if a schema is provided [cite: 166-167]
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
            
            # Extract usage metrics for telemetry Fix [cite: 168]
            prompt_tokens = data.get("prompt_eval_count", 0)
            gen_tokens = data.get("eval_count", 0)
            response_text = data.get("response", "")

            # --- LLM CHAT LOGGER ---
            if self.log_dir:
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
                log_file = os.path.join(self.log_dir, f"chat_{timestamp}.txt")
                with open(log_file, "w", encoding="utf-8") as f:
                    f.write(f"=== PROMPT ({prompt_tokens} tokens) ===\n{prompt}\n\n")
                    f.write(f"=== RESPONSE ({gen_tokens} tokens) ===\n{response_text}\n")
            
            return response_text
        except Exception as error:
            raise RuntimeError(f"Ollama generation failed: {error}") from error

class OpenAIClient:
    def __init__(self, model: str) -> None:
        from openai import OpenAI
        self.client = OpenAI()
        self.model = model

    def generate(self, prompt: str, json_mode: bool = False, schema: Optional[Dict[str, Any]] = None) -> str:
        """Generates a response from OpenAI. Now defaults to natural language [cite: 170-171]."""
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

def get_llm(provider: str, model: str, context_window: int = 4096, log_dir: Optional[str] = None) -> LLMClient:
    """Factory function to retrieve the appropriate LLM client[cite: 172]."""
    if provider.lower() == "ollama":
        return OllamaClient(model=model, context_window=context_window, log_dir=log_dir)
    if provider.lower() == "openai":
        return OpenAIClient(model=model)
    raise ValueError(f"Unsupported provider: {provider}")