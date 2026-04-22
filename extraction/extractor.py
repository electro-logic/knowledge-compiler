from __future__ import annotations

import json
import uuid
from typing import Any, Dict, Optional

from ir.schema import IRBatch
from extraction.prompt_templates import IRPrompts


class IRExtractionError(Exception):
    pass


class KnowledgeExtractor:
    """
    Core extraction engine:
    Converts raw text chunks into validated Knowledge IR (IRBatch).
    """

    def __init__(self, llm_client):
        """
        llm_client must expose:
            - .generate(prompt: str) -> str
        """
        self.llm = llm_client

    # -------------------------
    # Public API
    # -------------------------
    def extract(self, chunk_text: str, max_retries: int = 2) -> IRBatch:
        """
        Main entry point:
        chunk_text → IRBatch
        """
        prompt = IRPrompts.extract_ir_chunk(chunk_text)
        raw_output = self.llm.generate(prompt)

        # ---------- DEBUG ----------
        print("\n[DEBUG] RAW LLM OUTPUT:")
        print("=" * 40)
        if raw_output:
            print(raw_output[:500] + "..." if len(raw_output) > 500 else raw_output)
        else:
            print("[EMPTY RESPONSE]")
        print("=" * 40)
        # ---------------------------

        # Step 1: try direct parse
        parsed = self._try_parse(raw_output)
        if parsed:
            return parsed

        # Step 2: repair loop
        for attempt in range(max_retries):
            print(f"[DEBUG] Repair attempt {attempt + 1}")
            repaired = self._repair(raw_output)
            parsed = self._try_parse(repaired)
            if parsed:
                return parsed
            raw_output = repaired

        raise IRExtractionError("Failed to extract valid IRBatch after retries")

    # -------------------------
    # Parsing & Normalization
    # -------------------------
    def _try_parse(self, text: str) -> Optional[IRBatch]:
        """
        Attempts strict JSON → IRBatch validation.
        Applies normalization to handle common LLM mistakes.
        """
        try:
            data = json.loads(text)
            data = self._normalize_ir(data)
            return IRBatch.model_validate(data)
        except json.JSONDecodeError as e:
            print(f"[DEBUG] JSON decode error: {e}")
            print(f"[DEBUG] Failed text snippet: {text[:200]}")
        except Exception as e:
            print(f"[DEBUG] Pydantic validation error: {e}")
        return None

    def _normalize_ir(self, data: dict) -> dict:
        """
        Convert string arrays to proper node dicts if the model output
        is overly simplified (e.g., "concepts": ["metastability"]).
        """
        # Fix concepts
        if isinstance(data.get("concepts"), list):
            new_concepts = []
            for item in data["concepts"]:
                if isinstance(item, str):
                    new_concepts.append({
                        "id": f"concept_{item.replace(' ', '_').lower()}",
                        "type": "concept",
                        "name": item,
                        "description": item,
                        "confidence": 0.8
                    })
                else:
                    new_concepts.append(item)
            data["concepts"] = new_concepts

        # Fix patterns
        if isinstance(data.get("patterns"), list):
            new_patterns = []
            for item in data["patterns"]:
                if isinstance(item, str):
                    new_patterns.append({
                        "id": f"pattern_{item.replace(' ', '_').lower()}",
                        "type": "pattern",
                        "name": item,
                        "problem": "",
                        "solution": item,
                        "when_to_use": "",
                        "confidence": 0.8
                    })
                else:
                    new_patterns.append(item)
            data["patterns"] = new_patterns

        # Fix failures
        if isinstance(data.get("failures"), list):
            new_failures = []
            for item in data["failures"]:
                if isinstance(item, str):
                    new_failures.append({
                        "id": f"failure_{item.replace(' ', '_').lower()}",
                        "type": "failure",
                        "name": item,
                        "symptoms": [item],
                        "root_causes": [],
                        "fixes": [],
                        "confidence": 0.8
                    })
                else:
                    new_failures.append(item)
            data["failures"] = new_failures

        # Fix evidence
        if isinstance(data.get("evidence"), list):
            new_evidence = []
            for item in data["evidence"]:
                if isinstance(item, str):
                    new_evidence.append({
                        "id": f"ev_{uuid.uuid4().hex[:6]}",
                        "type": "evidence",
                        "source": "input",
                        "text_span": item,
                    })
                else:
                    new_evidence.append(item)
            data["evidence"] = new_evidence

        # Fix relations (ensure required fields exist)
        if isinstance(data.get("relations"), list):
            for rel in data["relations"]:
                if isinstance(rel, dict):
                    # If missing 'id', generate one
                    if "id" not in rel:
                        rel["id"] = f"rel_{uuid.uuid4().hex[:6]}"
                    # If 'type' is not 'relation', force it
                    if rel.get("type") != "relation":
                        rel["type"] = "relation"
                    # If model used 'from'/'to' instead of 'source'/'target'
                    if "from" in rel and "source" not in rel:
                        rel["source"] = rel.pop("from")
                    if "to" in rel and "target" not in rel:
                        rel["target"] = rel.pop("to")
                    # Ensure 'relation' field exists
                    if "relation" not in rel:
                        # Try to map from a 'type' field (if present)
                        rel["relation"] = rel.get("type", "related_to")
                        if rel["relation"] not in [
                            "causes", "depends_on", "used_in", "fixes",
                            "contradicts", "part_of", "similar_to", "implements"
                        ]:
                            rel["relation"] = "related_to"

        return data

    # -------------------------
    # Repair mechanism
    # -------------------------
    def _repair(self, broken_output: str) -> str:
        """
        Uses LLM to fix malformed JSON without changing meaning.
        """
        prompt = IRPrompts.repair_json_prompt(broken_output)
        return self.llm.generate(prompt)