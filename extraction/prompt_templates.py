"""
Defines the instruction set and few-shot examples for the LLM extraction engine.
v3.2: Fully synchronized with the expanded engineering schema and domain strings.
"""

import json
from textwrap import dedent


class IRPrompts:
    @staticmethod
    def extract_ir_chunk(chunk_text: str) -> str:
        # Example 1: Updated to match singular FailureNode schema and domain strings
        ex1_input = "Metastability occurs when setup and hold times are violated in flip-flops."
        ex1_output = {
            "concepts": [
                {
                    "id": "concept_metastability",
                    "name": "Metastability",
                    "description": "A condition where a signal fails to settle into a stable state.",
                    "domain": "digital_logic"
                },
                {
                    "id": "concept_timing_constraints",
                    "name": "Setup and Hold Times",
                    "description": "Timing parameters required for stable flip-flop operation.",
                    "domain": "digital_logic"
                }
            ],
            "failures": [
                {
                    "id": "fail_timing_violation",
                    "name": "Timing Violation",
                    "symptom": "Unpredictable logic states and system hangs.",
                    "root_cause": "Violating setup/hold time requirements at a flip-flop input.",
                    "fix": "Implement a two flip-flop synchronizer or increase clock period."
                }
            ],
            "relations": [
                {
                    "source": "concept_timing_constraints",
                    "target": "concept_metastability",
                    "relation": "causes",
                    "confidence": 1.0
                }
            ]
        }

        # Example 2: Design Pattern tradeoffs sync
        ex2_input = "Pipelining inserts registers to fix negative slack but increases latency."
        ex2_output = {
            "patterns": [
                {
                    "id": "pattern_pipelining",
                    "name": "Pipelining",
                    "problem": "Negative slack in long combinational paths.",
                    "solution": "Insert intermediate registers to break the path.",
                    "tradeoffs": [
                        "Increases overall system latency.",
                        "Consumes more flip-flop resources."
                    ]
                }
            ],
            "relations": [
                {
                    "source": "pattern_pipelining",
                    "target": "concept_negative_slack",
                    "relation": "fixes",
                    "confidence": 1.0
                }
            ]
        }

        return dedent(f"""
            Task: Extract a Hardware Engineering Knowledge IR from the provided text.
            
            Strict Guidelines:
            1. Output ONLY valid JSON.
            2. "domain" MUST be a single string (e.g., "digital_logic"). NEVER a list.
            3. Relation types: causes, depends_on, used_in, fixes, contradicts, part_of, similar_to, implements, prevents, mitigates, increases, decreases, trades_off.
            4. For Failures: "symptom", "root_cause", and "fix" must be single STRINGS, not lists.
            5. USE EXACT IDs: Relations 'source' and 'target' must match defined 'id' fields exactly.
            6. DIRECTIONALITY: Source acts upon Target (e.g., Pattern --fixes--> Failure).
            
            ---
            Example 1:
            Input: "{ex1_input}"
            Output: {json.dumps(ex1_output, indent=2)}

            ---
            Example 2:
            Input: "{ex2_input}"
            Output: {json.dumps(ex2_output, indent=2)}

            ---
            Now, process the following text:
            Input: "{chunk_text}"
            Output:
        """)

    @staticmethod
    def repair_json_prompt(broken_json: str) -> str:
        return dedent(f"""
            The following JSON violates the Hardware IR schema. 
            Fix formatting and ensure:
            - "domain" is a STRING.
            - "symptom", "root_cause", "fix" are STRINGS.
            - "tradeoffs" is a LIST of strings.
            
            Broken Input:
            {broken_json}

            Fixed Output (JSON only):
        """)