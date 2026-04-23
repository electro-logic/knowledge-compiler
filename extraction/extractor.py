"""
Extracts structured Knowledge IR using few-shot prompting.
v3.2: Synchronized with the expanded schema, domain strings, and singular failure fields.
"""

import json
import re
import uuid
import logging
from textwrap import dedent
from typing import Any, Dict, List, Optional

from ir.schema import IRBatch
from extraction.prompt_templates import IRPrompts


class KnowledgeExtractor:
    def __init__(self, llm_client: Any) -> None:
        self.llm = llm_client
        self.logger = logging.getLogger(__name__)

    def extract(self, chunk_text: str, lexicon: str = "", max_retries: int = 1) -> IRBatch:
        """Prompts the LLM to extract entities and relationships in a strict JSON format."""
        prompt = IRPrompts.extract_ir_chunk(chunk_text, lexicon)
        raw_output = self.llm.generate(prompt, json_mode=True)
                
        parsed_batch = self._try_parse(raw_output)
        if parsed_batch:
            return parsed_batch

        for attempt in range(max_retries):
            self.logger.debug(f"Repair attempt {attempt + 1}")
            repaired_output = self._repair(raw_output)
            parsed_batch = self._try_parse(repaired_output)
            if parsed_batch:
                return parsed_batch
            raw_output = repaired_output
            
        self.logger.error("LLM failed to produce valid IR after normalization.")
        return IRBatch()

    def _try_parse(self, text: str) -> Optional[IRBatch]:
        """Cleans, parses, and normalizes the JSON before running Pydantic validation."""
        cleaned_text = self._clean_json_string(text)
        if not cleaned_text:
            return None
            
        try:
            raw_data = json.loads(cleaned_text)
            normalized_data = self._normalize_ir(raw_data)
            return IRBatch.model_validate(normalized_data)
        except Exception as error:
            self.logger.debug(f"Validation failed: {error}")
            return None

    def _clean_json_string(self, text: str) -> str:
        """Strips markdown backticks and isolates the JSON payload."""
        clean_text = text.strip()
        pattern = r"`{3}(?:json)?\s*([\s\S]*?)\s*`{3}"
        json_match = re.search(pattern, clean_text, re.IGNORECASE)
        
        if json_match:
            return json_match.group(1).strip()
            
        start, end = clean_text.find('{'), clean_text.rfind('}')
        return clean_text[start:end + 1].strip() if start != -1 and end != -1 else clean_text

    def _force_string_list(self, val: Any) -> List[str]:
        """Forces any LLM array output into a flat list of strings to satisfy Pydantic."""
        if not isinstance(val, list):
            return []
            
        cleaned = []
        for item in val:
            if isinstance(item, dict):
                # If the LLM generated a dict (e.g., {'positive': '...', 'negative': '...'}), flatten it.
                flattened = " | ".join([f"{str(k).capitalize()}: {v}" for k, v in item.items()])
                cleaned.append(flattened)
            else:
                cleaned.append(str(item))
        return cleaned

    def _normalize_ir(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Enforces type constraints and generates missing IDs before validation."""
        for key in ["concepts", "patterns", "failures", "evidence"]:
            if not isinstance(data.get(key), list):
                data[key] = []

        valid_sub_types = {"component", "property", "phenomenon", "process", "principle"}

        for item in data["concepts"]:
            if not isinstance(item, dict): continue
            item["id"] = str(item.get("id") or uuid.uuid4().hex[:6])
            item["name"] = str(item.get("name") or "Unnamed Concept")
            
            # --- NEW: SUB-TYPE NORMALIZATION ---
            raw_sub = str(item.get("sub_type", "principle")).lower().strip()
            item["sub_type"] = raw_sub if raw_sub in valid_sub_types else "principle"
            # -----------------------------------
            
            item["description"] = str(item.get("description") or "No description provided.")
            item["importance"] = float(item.get("importance", 0.5) or 0.5)
            item["domain"] = str(item.get("domain") or "digital_logic") 
            
            for list_key in ["aliases"]:
                item[list_key] = self._force_string_list(item.get(list_key))

        for item in data["patterns"]:
            if not isinstance(item, dict): continue
            item["id"] = str(item.get("id") or uuid.uuid4().hex[:6])
            item["name"] = str(item.get("name") or "Unnamed Pattern")
            item["problem"] = str(item.get("problem") or "Unspecified problem.")
            item["solution"] = str(item.get("solution") or "Unspecified solution.")
            item["when_to_use"] = str(item.get("when_to_use") or "Not specified.")
            item["tradeoffs"] = self._force_string_list(item.get("tradeoffs"))

        for item in data["failures"]:
            if not isinstance(item, dict): continue
            item["id"] = str(item.get("id") or uuid.uuid4().hex[:6])
            item["name"] = str(item.get("name") or "Unnamed Failure")
            item["symptom"] = str(item.get("symptom") or "Unknown symptom")       
            item["root_cause"] = str(item.get("root_cause") or "Unknown cause") 
            item["fix"] = str(item.get("fix") or "Unknown fix")                 
            for list_key in ["related_concepts"]:
                item[list_key] = self._force_string_list(item.get(list_key))

        for item in data["evidence"]:
            if not isinstance(item, dict): continue
            item["id"] = str(item.get("id") or uuid.uuid4().hex[:6])
            item["source"] = str(item.get("source") or "Unknown source")
            item["text_span"] = str(item.get("text_span") or "Unknown text")

        valid_ids = set()
        for key in ["concepts", "patterns", "failures", "evidence"]:
            for item in data.get(key, []):
                if isinstance(item, dict) and "id" in item:
                    valid_ids.add(item["id"])

        if isinstance(data.get("relations"), list):
            valid_relations = {
                "causes", "depends_on", "used_in", "fixes", 
                "contradicts", "part_of", "similar_to", "implements",
                "prevents", "mitigates", "increases", "decreases", "trades_off" 
            }
            mapping = {
                "uses": "used_in", 
                "uses_in": "used_in",
                "contains": "part_of", 
                "belongs_to": "part_of", 
                "leads_to": "causes", 
                "solves": "fixes"
            }
            cleaned = []
            for rel in data["relations"]:
                if not isinstance(rel, dict): continue
                src = str(rel.get("source") or rel.get("from") or "")
                tgt = str(rel.get("target") or rel.get("to") or "")
                if src not in valid_ids or tgt not in valid_ids:
                    continue 
                
                rel["source"] = src
                rel["target"] = tgt
                rel_val = str(rel.get("relation", "similar_to")).lower().strip()
                rel_val = mapping.get(rel_val, rel_val)
                rel["relation"] = rel_val if rel_val in valid_relations else "similar_to"
                rel["id"] = str(rel.get("id") or uuid.uuid4().hex[:6])
                rel["type"] = "relation"
                val = rel.get("evidence_ids")
                rel["evidence_ids"] = val if isinstance(val, list) else []
                cleaned.append(rel)
            data["relations"] = cleaned
            
        return data

    def _repair(self, broken_output: str) -> str:
        """Asks the LLM to fix malformed JSON outputs."""
        return self.llm.generate(
            IRPrompts.repair_json_prompt(broken_output), 
            json_mode=True
        )