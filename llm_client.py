"""
LLM provider abstraction for Knowledge Compiler.

Provides OllamaClient (local), OpenAICompatClient (local OpenAI-compatible
servers, e.g. LM Studio) and OpenAIClient (cloud) behind a shared LLMClient
protocol. CachedLLMClient wraps any inner client with a SQLite-backed cache
(graph/llm_cache.py). get_llm() is the factory entry point used by main.py;
set CACHE_ENABLED=false to bypass caching entirely.

v8: the Ollama runtime no longer exists on the dev box; LM Studio serves an
OpenAI-compatible API on http://localhost:1234. Existing call sites keep
passing provider="ollama" — set KC_LLM_PROVIDER=lmstudio (plus optionally
KC_LLM_BASE_URL) to redirect every get_llm() call without code changes.
"""
import json
import logging
import os
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Protocol

import requests


# Model defaults. The historical (Ollama-era) names are kept; override per
# machine with env vars, e.g. for LM Studio:
#   KC_LLM_PROVIDER=lmstudio KC_EXTRACTION_MODEL=<lms id> KC_REASONER_MODEL=<lms id>
DEFAULT_EXTRACTION_MODEL = os.environ.get("KC_EXTRACTION_MODEL", "phi4:14b")
DEFAULT_REASONER_MODEL = os.environ.get("KC_REASONER_MODEL", "deepseek-r1:14b")
DEFAULT_EMBEDDING_MODEL = os.environ.get("KC_EMBEDDING_MODEL", "mxbai-embed-large")


def _api_key_headers() -> Dict[str, str]:
    """Bearer header for hosted OpenAI-compatible APIs (e.g. DeepSeek).
    The key is read from KC_LLM_API_KEY_FILE so it never sits in the
    environment or a log. A label line above the key is tolerated."""
    key_file = os.environ.get("KC_LLM_API_KEY_FILE")
    if not key_file:
        return {}
    lines = [l.strip() for l in Path(key_file).expanduser().read_text(encoding="utf-8").splitlines() if l.strip()]
    key = next((l for l in lines if l.startswith("sk-")), lines[-1])
    return {"Authorization": f"Bearer {key}"}


# ──────────────────────────────────────────────────────────────────────────────
# GPU residency check — surfaces partial CPU offload before heavy LLM phases
# ──────────────────────────────────────────────────────────────────────────────

# Threshold below which a model is flagged as not fully GPU-resident.
# Ollama can place a few weight layers on CPU even when the model "fits",
# so we treat anything < 99% as partial offload.
_FULL_GPU_THRESHOLD = 0.99


def check_ollama_gpu_residency(
    model_names: List[str],
    base_url: str = "http://localhost:11434",
    force_load: bool = True,
    timeout: int = 30,
) -> Dict[str, Dict[str, Any]]:
    """Reports each model's GPU vs. CPU residency and warns on partial offload.

    Workflow:
      1. If `force_load=True`, send each named model a tiny prompt with
         `keep_alive=5m` so Ollama loads it (subsequent /api/ps reflects
         the actual placement Ollama chose given current VRAM).
      2. Query /api/ps and compute vram/total ratio per loaded model.
      3. Log INFO when fully resident, WARNING with prominent offload
         percentage when partially CPU-bound.

    Returns a dict keyed by model name with keys: size_bytes, vram_bytes,
    gpu_pct (0-100), fully_resident (bool), loaded (bool). Models not
    loaded after the optional warm-up are returned with loaded=False.

    Designed for callers that want to abort or warn the user before
    starting a long ingestion phase. Failures (Ollama unreachable, etc.)
    are logged at WARNING and return an empty dict — callers should treat
    that as "unknown placement, proceed at your own risk".
    """
    log = logging.getLogger("GPUCheck")
    results: Dict[str, Dict[str, Any]] = {}

    if force_load:
        for name in model_names:
            try:
                requests.post(
                    f"{base_url.rstrip('/')}/api/generate",
                    json={
                        "model": name,
                        "prompt": " ",
                        "stream": False,
                        "keep_alive": "5m",
                        "options": {"num_predict": 1},
                    },
                    timeout=timeout,
                )
            except Exception as exc:
                log.warning("Could not warm-load model '%s' for GPU check: %s", name, exc)

    try:
        resp = requests.get(f"{base_url.rstrip('/')}/api/ps", timeout=5)
        resp.raise_for_status()
        loaded = {m["name"]: m for m in resp.json().get("models", [])}
    except Exception as exc:
        log.warning("Cannot query Ollama /api/ps for GPU residency: %s", exc)
        return {}

    any_partial = False
    any_loaded = False
    for name in model_names:
        # Ollama reports model names with and without ":latest" suffix; tolerate both.
        info = loaded.get(name) or loaded.get(f"{name}:latest")
        if info is None:
            results[name] = {
                "size_bytes": 0, "vram_bytes": 0,
                "gpu_pct": 0.0, "fully_resident": False, "loaded": False,
            }
            cause = "after warm-up" if force_load else "(skipped warm-up)"
            log.warning(
                "Model '%s' is not loaded in Ollama %s — "
                "first inference call will pay full cold-start cost.",
                name, cause,
            )
            continue
        any_loaded = True

        size = int(info.get("size", 0))
        vram = int(info.get("size_vram", 0))
        ratio = (vram / size) if size > 0 else 0.0
        gpu_pct = ratio * 100.0
        fully_resident = ratio >= _FULL_GPU_THRESHOLD

        results[name] = {
            "size_bytes": size, "vram_bytes": vram,
            "gpu_pct": gpu_pct, "fully_resident": fully_resident, "loaded": True,
        }

        if fully_resident:
            log.info(
                "[GPU] %s: 100%% on GPU (%.2f GB VRAM)",
                name, vram / 1e9,
            )
        else:
            any_partial = True
            cpu_bytes = size - vram
            log.warning(
                "[GPU] PARTIAL CPU OFFLOAD: %s is only %.0f%% on GPU "
                "(%.2f GB VRAM, %.2f GB on CPU). "
                "Inference will be 5-10x slower than GPU-resident. "
                "Free VRAM (e.g. close other GPU apps) and reload the model.",
                name, gpu_pct, vram / 1e9, cpu_bytes / 1e9,
            )

    if any_partial:
        log.warning(
            "[GPU] One or more models are partially on CPU. "
            "Long-running phases (extraction, relink with cache misses) "
            "will be SIGNIFICANTLY slower. Consider aborting and freeing VRAM.",
        )
    elif any_loaded:
        loaded_count = sum(1 for r in results.values() if r["loaded"])
        log.info(
            "[GPU] All %d loaded model(s) fully GPU-resident.", loaded_count,
        )

    return results


class LLMClient(Protocol):
    """Structural protocol satisfied by any client that implements generate()."""

    def generate(
        self,
        prompt: str,
        json_mode: bool = False,
        schema: Optional[Dict[str, Any]] = None,
    ) -> str: ...


def _write_llm_log(
    log_dir: str,
    model: str,
    prompt: str,
    response: str,
    p_tokens: int,
    g_tokens: int,
    elapsed: float,
    ctx_window: int,
    ctx_used: int,
    logger: logging.Logger,
) -> None:
    """Writes a timestamped prompt/response pair with performance metrics."""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    # Thread id keeps names unique when terms are extracted in parallel.
    log_file = os.path.join(log_dir, f"chat_{timestamp}_{threading.get_ident()}.txt")
    ctx_pct = (ctx_used / ctx_window * 100) if ctx_window else 0
    tok_per_sec = g_tokens / elapsed if elapsed > 0 else 0
    try:
        with open(log_file, "w", encoding="utf-8") as f:
            f.write(
                f"=== METRICS ===\n"
                f"model        : {model}\n"
                f"elapsed      : {elapsed:.2f}s\n"
                f"prompt_tokens: {p_tokens}\n"
                f"gen_tokens   : {g_tokens}\n"
                f"ctx_used     : {ctx_used} / {ctx_window}  ({ctx_pct:.1f}%)\n"
                f"tok/s        : {tok_per_sec:.1f}\n\n"
            )
            f.write(f"=== PROMPT ({p_tokens} tokens) ===\n{prompt}\n\n")
            f.write(f"=== RESPONSE ({g_tokens} tokens) ===\n{response}\n")
    except OSError as e:
        logger.warning(f"Failed to write LLM log: {e}")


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
        _write_llm_log(
            self.log_dir, self.model, prompt, response,
            p_tokens, g_tokens, elapsed, ctx_window, ctx_used, self.logger,
        )


class OpenAICompatClient:
    """Client for local OpenAI-compatible servers (LM Studio, llama.cpp server).

    Mirrors OllamaClient's contract: deterministic sampling (temperature=0,
    top_p=0.1), json_mode / JSON-schema structured output, and the same
    per-call metrics log format. Never downloads models — model management
    belongs to the serving app; a missing model logs a warning listing what
    the server offers.

    Notes vs. Ollama:
      - context window is fixed at model-load time by the server, not per
        request; `context_window` here is used only for ctx-% logging.
      - sampling can be overridden via KC_LLM_TEMPERATURE / KC_LLM_TOP_P
        (reasoning models like Phi-4-reasoning-plus recommend temp>0);
        defaults preserve the legacy deterministic contract.
      - request timeout defaults to 600s (CPU/MoE synthesis can be slow);
        override via KC_LLM_TIMEOUT.
    """

    def __init__(
        self,
        model: str,
        context_window: int = 4096,
        log_dir: Optional[str] = None,
        base_url: Optional[str] = None,
    ) -> None:
        self.model = model
        self.context_window = context_window
        self.base_url = (base_url or os.environ.get("KC_LLM_BASE_URL", "http://localhost:1234")).rstrip("/")
        self.timeout = int(os.environ.get("KC_LLM_TIMEOUT", "600"))
        self.temperature = float(os.environ.get("KC_LLM_TEMPERATURE", "0.0"))
        self.top_p = float(os.environ.get("KC_LLM_TOP_P", "0.1"))
        self.max_tokens = int(os.environ.get("KC_LLM_MAX_TOKENS", "4096"))
        # Optional: "none" turns off thinking on hybrid reasoning models
        # (e.g. Gemma 4 in LM Studio), which otherwise spend the whole
        # max_tokens budget reasoning on long extraction prompts.
        self.reasoning_effort = os.environ.get("KC_LLM_REASONING_EFFORT") or None
        # Hosted OpenAI-compatible APIs (e.g. DeepSeek) need a bearer key.
        # Read it from a file so it never sits in the environment or a log.
        self._headers: Dict[str, str] = _api_key_headers()
        self.logger = logging.getLogger("OpenAICompatClient")
        self.log_dir = log_dir
        if self.log_dir:
            os.makedirs(self.log_dir, exist_ok=True)
        self._check_model_exists()

    def _check_model_exists(self) -> None:
        """Warns (never downloads) if the served model list lacks self.model."""
        try:
            resp = requests.get(f"{self.base_url}/v1/models", headers=_api_key_headers(), timeout=5)
            resp.raise_for_status()
            served = [m.get("id", "") for m in resp.json().get("data", [])]
            if self.model not in served:
                self.logger.warning(
                    "Model '%s' not in server catalog at %s. "
                    "Load/download it in the serving app first. Catalog has %d models.",
                    self.model, self.base_url, len(served),
                )
        except Exception as err:
            self.logger.warning(
                "Cannot reach OpenAI-compatible server at %s: %s", self.base_url, err
            )

    # Permissive stand-in for OpenAI's json_object mode, used on servers that
    # reject it. Constrains output to a JSON object without prescribing fields —
    # the same contract Ollama's `format: "json"` provided.
    _ANY_OBJECT_SCHEMA = {"type": "object", "additionalProperties": True}

    # base_url -> True when the server has been observed to reject json_object.
    # LM Studio (as of 0.3.x) answers 400 "'response_format.type' must be
    # 'json_schema' or 'text'"; probing once per endpoint avoids paying for a
    # failed request on every subsequent call.
    _json_object_unsupported: Dict[str, bool] = {}

    def _json_mode_format(self) -> Dict[str, Any]:
        if self._json_object_unsupported.get(self.base_url):
            return {
                "type": "json_schema",
                "json_schema": {"name": "kc_json", "strict": False,
                                "schema": self._ANY_OBJECT_SCHEMA},
            }
        return {"type": "json_object"}

    def generate(
        self,
        prompt: str,
        json_mode: bool = False,
        schema: Optional[Dict[str, Any]] = None,
    ) -> str:
        """Sends a prompt via /v1/chat/completions and returns the response text.

        schema (a JSON Schema dict) uses the json_schema response_format
        (grammar-enforced on llama.cpp-based servers). json_mode requests the
        weaker json_object constraint, transparently downgrading to a
        permissive json_schema on servers that don't implement json_object.
        """
        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": self.temperature,
            "top_p": self.top_p,
            "stream": False,
            # Explicit and generous: the server default can be small, and a
            # reasoning model that spends its budget thinking then emits an
            # empty answer is indistinguishable from a model that failed.
            # Override with KC_LLM_MAX_TOKENS.
            "max_tokens": self.max_tokens,
        }
        if self.reasoning_effort:
            payload["reasoning_effort"] = self.reasoning_effort
        if schema:
            payload["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": "kc_structured", "strict": True, "schema": schema},
            }
        elif json_mode:
            payload["response_format"] = self._json_mode_format()

        t_start = time.perf_counter()
        try:
            response = requests.post(
                f"{self.base_url}/v1/chat/completions",
                json=payload,
                headers=self._headers,
                timeout=self.timeout,
            )
            # Retry whenever THIS request used json_object, not only for the
            # first request to notice: with parallel requests several can hit
            # the 400 before the flag is set, and each must retry.
            if (response.status_code == 400 and json_mode and not schema
                    and "response_format" in response.text
                    and payload.get("response_format", {}).get("type") == "json_object"):
                if not self._json_object_unsupported.get(self.base_url):
                    self._json_object_unsupported[self.base_url] = True
                    self.logger.info(
                        "Server at %s rejects response_format=json_object; "
                        "using a permissive json_schema for json_mode from now on.",
                        self.base_url,
                    )
                payload["response_format"] = self._json_mode_format()
                t_start = time.perf_counter()
                response = requests.post(
                    f"{self.base_url}/v1/chat/completions",
                    json=payload,
                    headers=self._headers,
                    timeout=self.timeout,
                )
            if not response.ok:
                # raise_for_status() drops the body, which holds the reason.
                raise RuntimeError(f"HTTP {response.status_code}: {response.text[:300]}")
            data = response.json()

            elapsed = time.perf_counter() - t_start
            usage = data.get("usage", {}) or {}
            prompt_tokens = usage.get("prompt_tokens", 0)
            gen_tokens = usage.get("completion_tokens", 0)
            choice = (data.get("choices") or [{}])[0]
            message = choice.get("message") or {}
            response_text = message.get("content") or ""

            # Reasoning models (phi-4-reasoning-plus, deepseek-r1, qwen3-thinking …)
            # split their output: the chain of thought goes to `reasoning_content`
            # and the answer to `content`. If the model spent its budget thinking,
            # `content` arrives empty or as a stub — which looks like a model
            # failure but is a transport artifact. Salvage the answer from the
            # reasoning field rather than reporting an empty batch.
            if len(response_text.strip()) < 2:
                reasoning = message.get("reasoning_content") or message.get("reasoning") or ""
                if reasoning:
                    self.logger.warning(
                        "%s returned empty/stub content (%d chars) with %d chars of "
                        "reasoning_content; finish_reason=%s. Salvaging from reasoning field.",
                        self.model, len(response_text), len(reasoning),
                        choice.get("finish_reason"),
                    )
                    response_text = reasoning
            if choice.get("finish_reason") == "length":
                self.logger.warning(
                    "%s hit the token limit (finish_reason=length, %d completion tokens) — "
                    "output is truncated.", self.model, gen_tokens,
                )

            if self.log_dir:
                _write_llm_log(
                    self.log_dir, self.model, prompt, response_text,
                    prompt_tokens, gen_tokens,
                    elapsed, self.context_window, prompt_tokens + gen_tokens,
                    self.logger,
                )

            return response_text
        except Exception as err:
            raise RuntimeError(f"OpenAI-compatible generation failed: {err}") from err


def check_openai_server(
    model_names: List[str],
    base_url: Optional[str] = None,
) -> Dict[str, Dict[str, Any]]:
    """Best-effort pre-flight for OpenAI-compatible servers (LM Studio).

    The OpenAI surface exposes no VRAM-residency data (placement is fixed by
    the server's per-model load config), so this replaces the Ollama 99%-GPU
    check with what IS knowable: server reachability, catalog presence, and
    loaded state via LM Studio's native /api/v0/models when available.
    Returns {model: {"served": bool, "loaded": Optional[bool]}}.
    """
    log = logging.getLogger("GPUCheck")
    base = (base_url or os.environ.get("KC_LLM_BASE_URL", "http://localhost:1234")).rstrip("/")
    results: Dict[str, Dict[str, Any]] = {}

    try:
        resp = requests.get(f"{base}/v1/models", headers=_api_key_headers(), timeout=5)
        resp.raise_for_status()
        served = {m.get("id", "") for m in resp.json().get("data", [])}
    except Exception as exc:
        log.warning("OpenAI-compatible server unreachable at %s: %s", base, exc)
        return {}

    loaded_state: Dict[str, bool] = {}
    try:  # LM Studio native REST; absent on other servers.
        resp = requests.get(f"{base}/api/v0/models", timeout=5)
        if resp.ok:
            for m in resp.json().get("data", []):
                loaded_state[m.get("id", "")] = m.get("state") == "loaded"
    except Exception:
        pass

    for name in model_names:
        served_ok = name in served
        loaded = loaded_state.get(name)
        results[name] = {"served": served_ok, "loaded": loaded}
        if not served_ok:
            log.warning("[LLM] '%s' NOT in server catalog at %s.", name, base)
        elif loaded is False:
            log.info("[LLM] '%s' served but not loaded — first call pays load cost (or 404s if JIT loading is off).", name)
        else:
            log.info("[LLM] '%s' available at %s%s.", name, base, " (loaded)" if loaded else "")
    return results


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


class AnthropicClient:
    """Claude via the official Anthropic SDK, used when provider='anthropic'.

    Thinking is turned off (`between_tools`): extraction and synthesis are
    single-shot JSON/prose calls, and thinking tokens bill as output.
    The fixed part of KC's extraction prompt (instructions, lexicon, few-shot
    examples) is everything before the last 'Input: "'; it is sent as its own
    cached block so repeat calls in a build read it from the prompt cache.
    Credentials: ANTHROPIC_API_KEY or an `ant auth login` profile.
    """

    _SPLIT_MARKER = 'Input: "'

    def __init__(self, model: str, context_window: int = 0, log_dir: Optional[str] = None) -> None:
        import anthropic
        self.client = anthropic.Anthropic()
        self.model = model
        self.context_window = context_window
        self.max_tokens = int(os.environ.get("KC_LLM_MAX_TOKENS", "4096"))
        self.log_dir = log_dir
        if self.log_dir:
            os.makedirs(self.log_dir, exist_ok=True)
        self.logger = logging.getLogger("AnthropicClient")

    def _content(self, prompt: str) -> List[Dict[str, Any]]:
        cut = prompt.rfind(self._SPLIT_MARKER)
        if cut <= 0:
            return [{"type": "text", "text": prompt}]
        return [
            {"type": "text", "text": prompt[:cut], "cache_control": {"type": "ephemeral"}},
            {"type": "text", "text": prompt[cut:]},
        ]

    def generate(
        self,
        prompt: str,
        json_mode: bool = False,
        schema: Optional[Dict[str, Any]] = None,
    ) -> str:
        t_start = time.perf_counter()
        try:
            response = self.client.beta.messages.create(
                model=self.model,
                max_tokens=self.max_tokens,
                thinking={"type": "between_tools"},
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
                messages=[{"role": "user", "content": self._content(prompt)}],
            )
        except Exception as err:
            raise RuntimeError(f"Anthropic generation failed: {err}") from err
        if response.stop_reason == "refusal":
            raise RuntimeError(f"Anthropic refused the request: {response.stop_details}")
        if response.stop_reason == "max_tokens":
            self.logger.warning("%s hit max_tokens; output is truncated.", self.model)
        text = "".join(b.text for b in response.content if b.type == "text")
        u = response.usage
        cache_read = u.cache_read_input_tokens or 0
        cache_write = u.cache_creation_input_tokens or 0
        prompt_tokens = u.input_tokens + cache_read + cache_write
        if self.log_dir:
            _write_llm_log(
                self.log_dir, self.model, prompt, text,
                prompt_tokens, u.output_tokens,
                time.perf_counter() - t_start, self.context_window,
                prompt_tokens + u.output_tokens, self.logger,
            )
            # Exact billing split, for cost accounting.
            with open(os.path.join(self.log_dir, "anthropic_usage.jsonl"), "a", encoding="utf-8") as f:
                f.write(json.dumps({"model": response.model, "input": u.input_tokens,
                                    "cache_read": cache_read, "cache_write": cache_write,
                                    "output": u.output_tokens}) + "\n")
        return text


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

    KC_LLM_PROVIDER (env), when set, overrides the passed provider at every
    call site — the v8 switch for running the unmodified pipeline against
    LM Studio: KC_LLM_PROVIDER=lmstudio [KC_LLM_BASE_URL=http://host:1234].
    """
    provider = os.environ.get("KC_LLM_PROVIDER", provider)
    if provider.lower() == "ollama":
        inner: LLMClient = OllamaClient(model=model, context_window=context_window, log_dir=log_dir)
    elif provider.lower() in ("lmstudio", "openai-compat", "openai_compat"):
        inner = OpenAICompatClient(model=model, context_window=context_window, log_dir=log_dir)
    elif provider.lower() == "openai":
        inner = OpenAIClient(model=model)
    elif provider.lower() == "anthropic":
        inner = AnthropicClient(model=model, context_window=context_window, log_dir=log_dir)
    else:
        raise ValueError(
            f"Unsupported provider: '{provider}'. Valid options: ollama, lmstudio, openai, anthropic."
        )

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
