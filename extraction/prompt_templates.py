from textwrap import dedent

class IRPrompts:
    @staticmethod
    def extract_ir_chunk(chunk_text: str) -> str:
        return dedent(f"""
        You are a Knowledge Compiler. Extract structured knowledge from the text below.
        Output ONLY valid, raw JSON. Do not include markdown formatting, explanations, or conversational text.
        Your output must be a single JSON object matching this EXACT schema:
        {{
          "concepts": [
            {{
              "id": "unique_string_id",
              "type": "concept",
              "name": "Concept Name",
              "description": "Clear definition",
              "aliases": [],
              "domain": [],
              "importance": 0.5,
              "confidence": 0.9
            }}
          ],
          "patterns": [
            {{
              "id": "unique_string_id",
              "type": "pattern",
              "name": "Pattern Name",
              "problem": "What problem does it solve?",
              "solution": "How it works",
              "when_to_use": "Conditions for applicability",
              "tradeoffs": [],
              "code_snippet": null,
              "confidence": 0.9
            }}
          ],
          "failures": [
            {{
              "id": "unique_string_id",
              "type": "failure",
              "name": "Failure Name",
              "symptoms": ["observable symptom 1"],
              "root_causes": ["underlying cause"],
              "fixes": ["mitigation or solution"],
              "related_concepts": [],
              "confidence": 0.9
            }}
          ],
          "evidence": [
            {{
              "id": "unique_string_id",
              "type": "evidence",
              "source": "input_text",
              "page": null,
              "text_span": "exact quote from input"
            }}
          ],
          "relations": [
            {{
              "id": "unique_string_id",
              "type": "relation",
              "source": "concept_id_from_above",
              "target": "another_concept_id",
              "relation": "causes",
              "confidence": 0.9,
              "evidence_ids": []
            }}
          ]
        }}

        IMPORTANT RULES:
        - Use ONLY the relation types: "causes", "depends_on", "used_in", "fixes", "contradicts", "part_of", "similar_to", "implements".
        - Every node must have a unique 'id' (e.g., "concept_metastability").
        - Evidence nodes must contain an exact text span from the input.
        - Do NOT output strings in place of objects. Always use the full object structure.
        - Do NOT include markdown code fences (```json). Output raw JSON only.

        Now extract from the following text:

        {chunk_text}
        """)

    @staticmethod
    def repair_json_prompt(broken_json: str) -> str:
        return dedent(f"""
        You are a JSON repair system. Fix the following text so it becomes valid JSON that matches the Knowledge IR schema.

        Schema reminder:
        - concepts, patterns, failures, evidence must be arrays of objects with the fields described earlier.
        - If you see arrays of strings (e.g., "concepts": ["metastability"]), convert each string into a proper object: {{"id": "concept_...", "type": "concept", "name": "...", "description": "..."}}.

        Return ONLY the corrected JSON object.

        BROKEN OUTPUT:
        {broken_json}

        FIXED JSON:
        """)