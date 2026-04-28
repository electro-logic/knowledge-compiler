"""
Knowledge Extraction Engine for KIR generation.
v6.0: Refactored to use modular prompt management for domain-agnostic processing.
"""
import json
import logging
from typing import Any, Dict, Optional

from ir.schema import IRBatch
from extraction.prompt_templates import IRPrompts


class KnowledgeExtractor:
    def __init__(self, llm_client: Any, prompt_manager: IRPrompts, context_limit: int = 6144) -> None:
        self.llm = llm_client
        self.prompts = prompt_manager
        self.context_limit = context_limit
        self.logger = logging.getLogger("KnowledgeExtractor")

    def extract(self, chunk_text: str, lexicon: str = "", max_retries: int = 1) -> IRBatch:
        """Extracts structured IR from text using externalized domain instructions."""
        prompt = self.prompts.extract_ir_chunk(chunk_text, lexicon)
        
        try:
            # Force JSON mode for extraction as defined in v5.3 hardening
            response_text = self.llm.generate(prompt, json_mode=True)
            return self._parse_and_validate(response_text, chunk_text)
        except Exception as e:
            self.logger.error(f"Extraction failed: {e}")
            if max_retries > 0:
                return self._repair_and_retry(prompt, str(e), chunk_text, max_retries - 1)
            return IRBatch()

    def _parse_and_validate(self, response_text: str, original_text: str) -> IRBatch:
        """Parses LLM output into the Pydantic IRBatch model."""
        try:
            data = json.loads(self._sanitize_json(response_text))
            
            # v5.3: Ensure telemetry metadata is captured for the CLI runner
            if "metadata" not in data:
                data["metadata"] = {}
            
            # Calculate a rough context usage for telemetry
            data["metadata"]["usage_pct"] = len(original_text) / self.context_limit
            
            return IRBatch(**data)
        except Exception as e:
            self.logger.warning(f"Schema validation failed: {e}")
            raise ValueError(f"Invalid KIR format: {e}")

    def _repair_and_retry(self, original_prompt: str, error_msg: str, original_text: str, retries: int) -> IRBatch:
        """Attempts to fix malformed JSON or schema violations using the repair instruction set."""
        self.logger.info("Initiating structural repair pass...")
        repair_prompt = self.prompts.repair_json_prompt(error_msg)
        
        try:
            fixed_response = self.llm.generate(repair_prompt, json_mode=True)
            return self._parse_and_validate(fixed_response, original_text)
        except Exception as e:
            if retries > 0:
                return self.extract(original_text, max_retries=retries)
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