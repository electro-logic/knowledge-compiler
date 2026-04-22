"""
Extracts structured Knowledge IR from raw text chunks.
Handles LLM interaction, robust JSON parsing, and self-healing normalization loops.
"""

import json
import re
import uuid
from typing import Any, Dict, Optional

from ir.schema import IRBatch
from extraction.prompt_templates import IRPrompts


class IRExtractionError(Exception):
    """Raised when the LLM fails to produce valid Knowledge IR after retries."""
    pass


class KnowledgeExtractor:
    def __init__(self, llm_client: Any) -> None:
        self.llm = llm_client

    def extract(self, chunk_text: str, max_retries: int = 2) -> IRBatch:
        prompt = IRPrompts.extract_ir_chunk(chunk_text)
        raw_output = self.llm.generate(prompt)

        print("\n[DEBUG] RAW LLM OUTPUT:")
        print("=" * 40)
        if raw_output:
            print(raw_output[:500] + "..." if len(raw_output) > 500 else raw_output)
        else:
            print("[EMPTY RESPONSE]")
        print("=" * 40)

        parsed_batch = self._try_parse(raw_output)
        if parsed_batch:
            return parsed_batch

        for attempt in range(max_retries):
            print(f"[DEBUG] Repair attempt {attempt + 1}")
            repaired_output = self._repair(raw_output)
            parsed_batch = self._try_parse(repaired_output)
            if parsed_batch:
                return parsed_batch
            raw_output = repaired_output

        raise IRExtractionError("Failed to extract valid IRBatch after retries")

    def _try_parse(self, text: str) -> Optional[IRBatch]:
        cleaned_text = self._clean_json_string(text)
        if not cleaned_text:
            return None
            
        try:
            raw_data = json.loads(cleaned_text)
            normalized_data = self._normalize_ir(raw_data)
            return IRBatch.model_validate(normalized_data)
        except json.JSONDecodeError as error:
            print(f"[DEBUG] JSON decode error: {error}")
        except Exception as error:
            print(f"[DEBUG] Pydantic validation error: {error}")
        return None

    def _clean_json_string(self, text: str) -> str:
        clean_text = text.strip()
        
        # Using {3} instead of literal backticks prevents markdown parser truncation
        pattern = r"`{3}(?:json)?\s*([\s\S]*?)\s*`{3}"
        json_match = re.search(pattern, clean_text, re.IGNORECASE)
        
        if json_match:
            return json_match.group(1).strip()
            
        start_index = clean_text.find('{')
        end_index = clean_text.rfind('}')
        
        if start_index != -1 and end_index != -1 and end_index > start_index:
            return clean_text[start_index:end_index + 1].strip()
            
        return clean_text

    def _normalize_ir(self, data: Dict[str, Any]) -> Dict[str, Any]:
        if isinstance(data.get("concepts"), list):
            processed_concepts = []
            for item in data["concepts"]:
                if isinstance(item, str):
                    item = {"id": f"concept_{item.replace(' ', '_').lower()}", "name": item}
                
                if isinstance(item, dict):
                    if "id" not in item:
                        item["id"] = f"concept_{uuid.uuid4().hex[:6]}"
                    item["type"] = "concept"
                    item.setdefault("name", "Unknown Concept")
                    item.setdefault("description", "")
                    processed_concepts.append(item)
            data["concepts"] = processed_concepts

        if isinstance(data.get("patterns"), list):
            processed_patterns = []
            for item in data["patterns"]:
                if isinstance(item, str):
                    item = {"id": f"pattern_{item.replace(' ', '_').lower()}", "name": item}
                
                if isinstance(item, dict):
                    if "id" not in item:
                        item["id"] = f"pattern_{uuid.uuid4().hex[:6]}"
                    item["type"] = "pattern"
                    item.setdefault("name", "Unknown Pattern")
                    item.setdefault("problem", "")
                    item.setdefault("solution", "")
                    item.setdefault("when_to_use", "")
                    processed_patterns.append(item)
            data["patterns"] = processed_patterns

        if isinstance(data.get("failures"), list):
            processed_failures = []
            for item in data["failures"]:
                if isinstance(item, str):
                    item = {"id": f"failure_{item.replace(' ', '_').lower()}", "name": item}
                
                if isinstance(item, dict):
                    if "id" not in item:
                        item["id"] = f"failure_{uuid.uuid4().hex[:6]}"
                    item["type"] = "failure"
                    item.setdefault("name", "Unknown Failure")
                    item.setdefault("symptoms", [])
                    item.setdefault("root_causes", [])
                    item.setdefault("fixes", [])
                    processed_failures.append(item)
            data["failures"] = processed_failures

        if isinstance(data.get("evidence"), list):
            processed_evidence = []
            for item in data["evidence"]:
                if isinstance(item, str):
                    item = {"id": f"ev_{uuid.uuid4().hex[:6]}", "text_span": item}
                
                if isinstance(item, dict):
                    if "id" not in item:
                        item["id"] = f"ev_{uuid.uuid4().hex[:6]}"
                    item["type"] = "evidence"
                    item.setdefault("source", "input_text")
                    item.setdefault("text_span", "")
                    processed_evidence.append(item)
            data["evidence"] = processed_evidence

        if isinstance(data.get("relations"), list):
            for relation in data["relations"]:
                if isinstance(relation, dict):
                    if "id" not in relation:
                        relation["id"] = f"rel_{uuid.uuid4().hex[:6]}"
                    
                    relation["type"] = "relation"
                    
                    if "from" in relation and "source" not in relation:
                        relation["source"] = relation.pop("from")
                    if "to" in relation and "target" not in relation:
                        relation["target"] = relation.pop("to")
                        
                    relation.setdefault("source", "unknown")
                    relation.setdefault("target", "unknown")
                    
                    if "relation" not in relation:
                        relation["relation"] = relation.get("type", "related_to")
                        valid_relations = {
                            "causes", "depends_on", "used_in", "fixes",
                            "contradicts", "part_of", "similar_to", "implements"
                        }
                        if relation["relation"] not in valid_relations:
                            relation["relation"] = "related_to"

        return data

    def _repair(self, broken_output: str) -> str:
        repair_prompt = IRPrompts.repair_json_prompt(broken_output)
        return self.llm.generate(repair_prompt)