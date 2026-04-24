"""
Defines the instruction set and few-shot examples for the LLM extraction engine.
Accepts a dynamic lexicon string to enforce user-managed canonical vocabulary.
"""

import json
from textwrap import dedent

class IRPrompts:
    @staticmethod
    def extract_ir_chunk(chunk_text: str, lexicon_context: str = "") -> str:
        # Example 1: Hardware Concept & Failure
        ex1_input = "Metastability occurs when setup and hold times are violated. A Two-Flip-Flop Synchronizer prevents metastability during Clock Domain Crossing."
        ex1_output = {
            "concepts": [
                {
                    "id": "concept_metastability",
                    "name": "Metastability",
                    "sub_type": "phenomenon",
                    "description": "A condition where a signal fails to settle into a stable state.",
                    "domain": "digital_logic"
                },
                {
                    "id": "concept_timing_constraints",
                    "name": "Setup and Hold Times",
                    "sub_type": "property",
                    "description": "Timing parameters required for stable flip-flop operation.",
                    "domain": "digital_logic"
                }
            ],
            "patterns": [
                {
                    "id": "pattern_two_ff_synchronizer",
                    "name": "Two-Flip-Flop Synchronizer",
                    "problem": "Metastability during Clock Domain Crossing.",
                    "solution": "Pass the asynchronous signal through two consecutive flip-flops.",
                    "tradeoffs": ["Adds two clock cycles of latency."]
                }
            ],
            "failures": [
                {
                    "id": "fail_timing_violation",
                    "name": "Timing Violation",
                    "symptom": "Unpredictable logic states.",
                    "root_cause": "Violating setup/hold time requirements.",
                    "fix": "Increase clock period."
                }
            ],
            "relations": [
                {
                    "source": "concept_timing_constraints",
                    "target": "concept_metastability",
                    "relation": "causes"
                },
                {
                    "source": "pattern_two_ff_synchronizer",
                    "target": "concept_metastability",
                    "relation": "prevents"
                }
            ]
        }

        # Example 2: Markdown Table Extraction
        ex2_input = """
        | Design Pattern | Problem Addressed | Tradeoffs |
        |---|---|---|
        | Asynchronous FIFO | Multi-bit data corruption in CDC | High logic utilization |
        | Clock Enable | Glitches from clock gating | None |
        """
        ex2_output = {
            "patterns": [
                {
                    "id": "pattern_asynchronous_fifo",
                    "name": "Asynchronous FIFO",
                    "problem": "Multi-bit data corruption in CDC.",
                    "solution": "Utilize an asynchronous FIFO buffer.",
                    "tradeoffs": ["High logic utilization."]
                },
                {
                    "id": "pattern_clock_enable",
                    "name": "Clock Enable",
                    "problem": "Glitches from clock gating.",
                    "solution": "Use clock enables instead of gating the clock tree.",
                    "tradeoffs": ["None."]
                }
            ],
            "failures": [
                {
                    "id": "fail_multi_bit_corruption",
                    "name": "Multi-bit Data Corruption",
                    "symptom": "Garbage data during transfer.",
                    "root_cause": "Unsynchronized multi-bit CDC.",
                    "fix": "Use an Asynchronous FIFO."
                },
                {
                    "id": "fail_clock_glitches",
                    "name": "Clock Glitches",
                    "symptom": "False triggers in logic.",
                    "root_cause": "Clock gating.",
                    "fix": "Use Clock Enables."
                }
            ],
            "relations": [
                {
                    "source": "pattern_asynchronous_fifo",
                    "target": "fail_multi_bit_corruption",
                    "relation": "fixes"
                },
                {
                    "source": "pattern_clock_enable",
                    "target": "fail_clock_glitches",
                    "relation": "fixes"
                }
            ]
        }
        
        # Inject the user's vocabulary if provided
        vocab_instruction = ""
        if lexicon_context:
            vocab_instruction = f"8. CANONICAL VOCABULARY: Prefer the following standardized terms when extracting entities:\n{lexicon_context}"

        return dedent(f"""
            Task: Extract structured hardware engineering knowledge from the provided text. You must break the text down into four specific categories: Concepts, Design Patterns, Failures, and the Causal Relations between them.

            Strict Guidelines:
            1. Output ONLY valid JSON matching the exact schema shown in the examples.
            2. "domain" MUST be a single string (e.g., "digital_logic"). NEVER a list.
            3. Relation types: causes, depends_on, used_in, fixes, contradicts, part_of, similar_to, implements, prevents, mitigates, increases, decreases, trades_off.
            4. For Failures: "symptom", "root_cause", and "fix" must be single STRINGS, not lists.
            5. USE EXACT IDs: Relations 'source' and 'target' must match defined 'id' fields exactly.
            6. DIRECTIONALITY (CRITICAL): The 'source' node acts upon the 'target' node. 
                - If A causes B: "source": "A", "target": "B", "relation": "causes"
                - If A fixes or prevents B: "source": "A", "target": "B", "relation": "prevents"
               DO NOT flip the source and target.
            7. ONTOLOGY AND CAUSALITY: You must assign a "sub_type" to every Concept:
                - "component" (Physical/logical objects: Gates, Wires, Registers)
                - "property" (Static limits or metrics: Setup Time, Clock Period)
                - "phenomenon" (Dynamic events or states: Clock Skew, Voltage Spikes)
                - "process" (Operations: Clock Domain Crossing, Arithmetic)
                - "principle" (Math/Laws: Boolean Logic, Truth Tables)
                THE LAW OF CAUSALITY: A "property" or "principle" CANNOT exert causal force. 
                - WRONG: [Setup Time] --causes--> [Timing Violation]
                - RIGHT: [Clock Skew] --causes--> [Timing Violation]
                Never use the "causes" relation if the source is a "property" or "principle".
                THE LAW OF AGENCY:
                - Only "pattern" or "component" nodes can use the relations "prevents", "fixes", or "mitigates".
                - A "property" (e.g., Setup Time) or "principle" is a static metric and CANNOT "prevent" anything. 
                - WRONG: [concept_setup_time] --prevents--> [fail_metastability]
                - RIGHT: [pattern_two_ff_synchronizer] --prevents--> [fail_metastability]                      
            {vocab_instruction}

            ---
            Example 1 (Standard Text):
            Input: "{ex1_input}"
            Output: {json.dumps(ex1_output, indent=2)}
            
            ---
            Example 2 (Markdown Tables):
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