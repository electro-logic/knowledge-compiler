"""
Defines the instruction set and few-shot examples for the LLM extraction engine.
Provides templates for raw IR extraction and malformed JSON repair.
"""

import json
from textwrap import dedent

class IRPrompts:
    @staticmethod
    def extract_ir_chunk(chunk_text: str) -> str:
        # Example 1: Hardware Concept & Failure (based on fpga_test.pdf)
        ex1_input = "Metastability occurs when setup and hold times are violated in flip-flops."
        ex1_output = {
            "concepts": [
                {
                    "id": "concept_metastability",
                    "name": "Metastability",
                    "description": "A condition where a signal fails to settle into a stable state.",
                    "importance": 0.9
                },
                {
                    "id": "concept_timing_constraints",
                    "name": "Setup and Hold Times",
                    "description": "Timing parameters required for stable flip-flop operation.",
                    "importance": 0.8
                }
            ],
            "failures": [
                {
                    "id": "fail_metastability_trigger",
                    "name": "Timing Violation",
                    "symptoms": ["Unpredictable logic states", "System hang"],
                    "root_causes": ["Setup/hold time violation"],
                    "fixes": ["Two flip-flop synchronizer"]
                }
            ],
            "relations": [
                {
                    "source": "fail_metastability_trigger",
                    "target": "concept_metastability",
                    "relation": "causes"
                }
            ]
        }

        # Example 2: Design Pattern (based on A structured VHDL design method.pdf)
        ex2_input = "The two-process method uses a combinational process for logic and a sequential process for registers."
        ex2_output = {
            "patterns": [
                {
                    "id": "pattern_two_process",
                    "name": "Two-Process Method",
                    "problem": "Unstructured dataflow VHDL is difficult to maintain.",
                    "solution": "Split entity into one combinational and one sequential process.",
                    "when_to_use": "Synchronous single-clock designs."
                }
            ],
            "relations": [
                {
                    "source": "pattern_two_process",
                    "target": "concept_vhdl_design",
                    "relation": "implements"
                }
            ]
        }

        return dedent(f"""
            Task: Extract a Knowledge Intermediate Representation (IR) from the provided hardware engineering text.
            
            Strict Guidelines:
            1. Output ONLY valid JSON. No conversational filler.
            2. Follow the Pydantic schema precisely.
            3. Relation types must be: causes, depends_on, used_in, fixes, contradicts, part_of, similar_to, implements.
            4. Use lowercase, underscore-separated IDs (e.g., 'concept_clock_skew').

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
            The following JSON is malformed or violates the schema for a Knowledge IRBatch.
            Fix the JSON formatting and ensure all required fields are present.
            
            Broken Input:
            {broken_json}

            Fixed Output (JSON only):
        """)