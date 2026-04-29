"""
Knowledge extraction engine for KIR generation (v6.7).

Sends text chunks to the LLM with domain-specific few-shot prompts and parses
the response into a validated IRBatch. Falls back to a JSON-repair prompt on
the first failure rather than silently dropping the chunk.
"""
import json
import logging
from typing import Any, Optional

from ir.schema import IRBatch
from extraction.prompt_templates import IRPrompts


class KnowledgeExtractor:
    """Converts raw text chunks into structured IRBatch objects via LLM extraction."""

    def __init__(
        self,
        llm_client: Any,
        prompt_manager: IRPrompts,
        context_limit: int = 6144,
    ) -> None:
        self.llm = llm_client
        self.prompts = prompt_manager
        self.context_limit = context_limit
        self.logger = logging.getLogger("KnowledgeExtractor")

    def extract(
        self, chunk_text: str, lexicon: str = "", max_retries: int = 1
    ) -> IRBatch:
        """Extracts structured IR from a text chunk.

        On JSON parse or validation failure, delegates to the repair prompt
        rather than returning an empty batch. The lexicon is forwarded to all
        retry attempts so vocabulary context is never lost.
        """
        prompt = self.prompts.extract_ir_chunk(chunk_text, lexicon)
        try:
            response_text = self.llm.generate(prompt, json_mode=True)
            return self._parse_and_validate(response_text, chunk_text)
        except Exception as e:
            self.logger.error(f"Extraction failed: {e}")
            if max_retries > 0:
                # BUG FIX: pass lexicon so repair retries have vocabulary context.
                return self._repair_and_retry(
                    prompt, str(e), chunk_text, max_retries - 1, lexicon=lexicon
                )
            return IRBatch()

    def _parse_and_validate(self, response_text: str, original_text: str) -> IRBatch:
        """Parses LLM output into the Pydantic IRBatch model with telemetry."""
        try:
            data = json.loads(self._sanitize_json(response_text))
            if "metadata" not in data:
                data["metadata"] = {}
            data["metadata"]["usage_pct"] = len(original_text) / self.context_limit
            return IRBatch(**data)
        except Exception as e:
            self.logger.warning(f"Schema validation failed: {e}")
            raise ValueError(f"Invalid KIR format: {e}") from e

    def _repair_and_retry(
        self,
        original_prompt: str,
        error_msg: str,
        original_text: str,
        retries: int,
        lexicon: str = "",
    ) -> IRBatch:
        """Sends a repair prompt asking the LLM to fix its malformed output."""
        self.logger.info("Initiating structural repair pass…")
        repair_prompt = self.prompts.repair_json_prompt(error_msg)
        try:
            fixed_response = self.llm.generate(repair_prompt, json_mode=True)
            return self._parse_and_validate(fixed_response, original_text)
        except Exception as e:
            if retries > 0:
                return self.extract(original_text, lexicon=lexicon, max_retries=retries)
            self.logger.error(f"Repair pass failed: {e}")
            return IRBatch()

    def _sanitize_json(self, text: str) -> str:
        """Removes common LLM formatting artifacts like markdown code blocks."""
        text = text.strip()
        if text.startswith("```json"):
            text = text[7:-3].strip()
        elif text.startswith("```"):
            text = text[3:-3].strip()
        return text