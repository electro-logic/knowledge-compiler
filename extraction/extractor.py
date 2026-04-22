"""
Extracts structured Knowledge IR with aggressive normalization.
Handles NoneType values and maps LLM synonyms to strict Pydantic Literals.
"""

import json
import re
import uuid
from typing import Any, Dict, Optional

from ir.schema import IRBatch
from extraction.prompt_templates import IRPrompts


class KnowledgeExtractor:
    def __init__(self, llm_client: Any) -> None:
        self.llm = llm_client

    def extract(self, chunk_text: str, max_retries: int = 1) -> IRBatch:
        """Reduced max_retries to 1; if normalization fails, we want to fail fast or move on."""
        prompt = IRPrompts.extract_ir_chunk(chunk_text)
        raw_output = self.llm.generate(prompt)

        parsed_batch = self._try_parse(raw_output)
        if parsed_batch:
            return parsed_batch

        for attempt in range(max_retries):
            print(f"  [DEBUG] Repair attempt {attempt + 1}")
            repaired_output = self._repair(raw_output)
            parsed_batch = self._try_parse(repaired_output)
            if parsed_batch:
                return parsed_batch
            raw_output = repaired_output

        raise RuntimeError("LLM failed to produce valid IR after normalization.")

    def _try_parse(self, text: str) -> Optional[IRBatch]:
        cleaned_text = self._clean_json_string(text)
        if not cleaned_text:
            return None
            
        try:
            raw_data = json.loads(cleaned_text)
            normalized_data = self._normalize_ir(raw_data)
            return IRBatch.model_validate(normalized_data)
        except Exception as error:
            print(f"  [DEBUG] Validation failed: {error}")
        return None

    def _clean_json_string(self, text: str) -> str:
        clean_text = text.strip()
        pattern = r"`{3}(?:json)?\s*([\s\S]*?)\s*`{3}"
        json_match = re.search(pattern, clean_text, re.IGNORECASE)
        if json_match:
            return json_match.group(1).strip()
        
        start, end = clean_text.find('{'), clean_text.rfind('}')
        return clean_text[start:end + 1].strip() if start != -1 and end != -1 else clean_text

    def _normalize_ir(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Strictly enforces Pydantic types by cleaning None values and mapping synonyms."""
        # Normalize core entities
        for key in ["concepts", "patterns", "failures", "evidence"]:
            if not isinstance(data.get(key), list):
                data[key] = []
            
            for item in data[key]:
                if not isinstance(item, dict): continue
                # Force ID to string and ensure it's not None
                item["id"] = str(item.get("id") or uuid.uuid4().hex[:6])
                # Ensure symptoms/causes/fixes are lists, never None
                for list_key in ["aliases", "domain", "symptoms", "root_causes", "fixes"]:
                    if list_key in item and (item[list_key] is None or not isinstance(item[list_key], list)):
                        item[list_key] = []

        # Specialized Relation Normalization
        if isinstance(data.get("relations"), list):
            valid_relations = {"causes", "depends_on", "used_in", "fixes", "contradicts", "part_of", "similar_to", "implements"}
            # Map common LLM hallucinations to valid literals
            mapping = {"uses": "used_in", "contains": "part_of", "belongs_to": "part_of", "leads_to": "causes", "solves": "fixes"}
            
            cleaned = []
            for rel in data["relations"]:
                if not isinstance(rel, dict): continue
                
                # Fix Source/Target (Must be strings, never None)
                src = rel.get("source") or rel.get("from")
                tgt = rel.get("target") or rel.get("to")
                rel["source"] = str(src) if src else "unknown_src"
                rel["target"] = str(tgt) if tgt else "unknown_tgt"
                
                # Fix Relation Type
                rel_val = str(rel.get("relation", "similar_to")).lower().strip()
                rel_val = mapping.get(rel_val, rel_val)
                rel["relation"] = rel_val if rel_val in valid_relations else "similar_to"
                
                rel["id"] = str(rel.get("id") or uuid.uuid4().hex[:6])
                rel["type"] = "relation"
                cleaned.append(rel)
            data["relations"] = cleaned

        return data

    def _repair(self, broken_output: str) -> str:
        return self.llm.generate(IRPrompts.repair_json_prompt(broken_output))