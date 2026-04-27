"""
Defines the instruction set and few-shot examples for the LLM extraction engine.
v5.1: Aligned few-shot examples with Context Scopes and new schema verbs.
"""

import json
from textwrap import dedent

class IRPrompts:
    @staticmethod
    def extract_ir_chunk(chunk_text: str, lexicon_context: str = "") -> str:
        # Example 1: Weighted Hardware Concept & Failure
        ex1_input = "Metastability occurs when setup and hold times are violated. A Two-Flip-Flop Synchronizer prevents metastability during Clock Domain Crossing in FPGAs."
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
            "relations": [
                {
                    "source": "concept_timing_constraints",
                    "target": "concept_metastability",
                    "relation": "causes",
                    "confidence": 0.95,
                    "reasoning": "Fundamental violation of flip-flop physics.",
                    "context_scope": "Universal"
                },
                {
                    "source": "pattern_two_ff_synchronizer",
                    "target": "concept_metastability",
                    "relation": "prevents",
                    "confidence": 0.90,
                    "reasoning": "Standard industry synchronization pattern.",
                    "context_scope": "FPGA Fabric"
                }
            ]
        }

        # Example 2: Markdown Table Extraction with Probabilistic Bias
        ex2_input = """
        | Design Pattern | Problem Addressed | Tradeoffs |
        |---|---|---|
        | Asynchronous FIFO | Multi-bit data corruption in CDC | High logic utilization |
        """
        ex2_output = {
            "patterns": [
                {
                    "id": "pattern_asynchronous_fifo",
                    "name": "Asynchronous FIFO",
                    "problem": "Multi-bit data corruption in CDC.",
                    "solution": "Utilize an asynchronous FIFO buffer.",
                    "tradeoffs": ["High logic utilization."]
                }
            ],
            "failures": [
                {
                    "id": "fail_multi_bit_corruption",
                    "name": "Multi-bit Data Corruption",
                    "symptom": "Garbage data during transfer.",
                    "root_cause": "Unsynchronized multi-bit CDC.",
                    "fix": "Use an Asynchronous FIFO."
                }
            ],
            "relations": [
                {
                    "source": "pattern_asynchronous_fifo",
                    "target": "fail_multi_bit_corruption",
                    "relation": "fixes",
                    "confidence": 1.0,
                    "reasoning": "Direct design fix for multi-bit CDC hazards.",
                    "context_scope": "Universal"
                }
            ]
        }
        
        vocab_instruction = ""
        if lexicon_context:
            vocab_instruction = f"9. CANONICAL VOCABULARY: Prefer these standardized terms:\n{lexicon_context}"

        return dedent(f"""
            Task: Extract hardware engineering knowledge for a Probabilistic Neuro-Symbolic Engine.
            You are a senior hardware architect tasked with converting text into a Knowledge Intermediate Representation (KIR).
            Strict Guidelines:
            1. Output ONLY valid JSON.
            2. Every relation MUST include a "confidence" (0.0-1.0) and "reasoning" string.
            3. "domain" MUST be a single string (e.g., "digital_logic").
            4. Relation types: causes, depends_on, used_in, fixes, contradicts, part_of, similar_to, implements, prevents, mitigates, increases, decreases, trades_off, enables, violates, correlates_with.
            5. IDs: Use lowercase_snake_case.
            6. DIRECTIONALITY: 'source' acts upon 'target'. (e.g., [Synchronizer] --prevents--> [Metastability]).
            7. CONTEXT SCOPE: Include a "context_scope" string on relations if the rule is specific to an architecture (e.g., "FPGA Fabric", "Mobile ASIC"). Default to "Universal".
            8. CAUSAL LAWS: 
                - A "property" or "principle" (Static Metrics) CANNOT "cause" or "prevent" anything.
                - Only "phenomenon" or "process" can "cause" a failure.
                - Only "pattern" or "component" can "prevent/fix" a failure.
            9. PROBABILISTIC SCORING:
                - 1.0: Canonical law or explicit textbook fact.
                - 0.8-0.9: Strongly implied causal link or industry best practice.
                - 0.5-0.7: Heuristic or circumstantial correlation.
            {vocab_instruction}            

            ---
            Example 1:
            Input: "{ex1_input}"
            Output: {json.dumps(ex1_output, indent=2)}
            
            ---
            Now, process the following text:
            Input: "{chunk_text}"
            Output:
        """)

    @staticmethod
    def repair_json_prompt(broken_json: str) -> str:
        return dedent(f"""
            The following JSON violates the Probabilistic IR schema. 
            Fix formatting and ensure:
            - "confidence" is a FLOAT between 0.0 and 1.0 for all relations.
            - "reasoning" is a STRING for all relations.
            - "domain" is a STRING.
            - "context_scope" is a STRING (default to "Universal") for all relations.

            Broken Input:
            {broken_json}

            Fixed Output (JSON only):
        """)