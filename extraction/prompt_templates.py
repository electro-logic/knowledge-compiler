"""
Instruction Manager for the Knowledge Compiler extraction engine.
v6.0: Prompt externalization. Replaces hardcoded strings with a dynamic JSON loader.
"""
import json
import logging
from pathlib import Path
from textwrap import dedent
from typing import Any, Dict

class IRPrompts:
    def __init__(self, config_path: str = "./domain_prompts.json") -> None:
        self.logger = logging.getLogger("IRPrompts")
        self.config_path = Path(config_path)
        self.prompt_data = self._load_config()

    def _load_config(self) -> Dict[str, Any]:
        """Hydrates the instruction set from the external domain_prompts.json."""
        try:
            if not self.config_path.exists():
                self.logger.error(f"Prompt config missing at {self.config_path}. Falling back to empty state.")
                return {}
            with open(self.config_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            self.logger.error(f"Failed to load prompt config: {e}")
            return {}

    def extract_ir_chunk(self, chunk_text: str, lexicon_context: str = "") -> str:
        """Dynamically assembles the extraction prompt using the domain schema."""
        ext_cfg = self.prompt_data.get("extraction", {})
        
        # Assemble guidelines and constraints
        guidelines = "\n".join([f"{i+1}. {g}" for i, g in enumerate(ext_cfg.get("guidelines", []))])
        laws = "\n".join([f"- {l}" for l in ext_cfg.get("causal_laws", [])])
        scoring = "\n".join([f"- {s}" for s in ext_cfg.get("probabilistic_scoring", [])])
        
        # Inject standard lexicon if provided [cite: 192]
        vocab_instruction = ""
        if lexicon_context:
            vocab_instruction = f"9. CANONICAL VOCABULARY: Prefer these standardized terms:\n{lexicon_context}"

        # Assemble few-shot examples [cite: 175-191]
        examples_block = ""
        for i, ex in enumerate(ext_cfg.get("few_shot_examples", [])):
            examples_block += (
                f"---\nExample {i+1}:\n"
                f"Input: \"{ex['input']}\"\n"
                f"Output: {json.dumps(ex['output'], indent=2)}\n"
            )

        return dedent(f"""
            Task: {ext_cfg.get('task_description', 'Knowledge Extraction')}
            {ext_cfg.get('system_role', '')}
            
            Strict Guidelines:
            {guidelines}
            
            Valid Relation Types: {", ".join(ext_cfg.get("relation_types", []))}
            
            CAUSAL LAWS:
            {laws}
            
            PROBABILISTIC SCORING:
            {scoring}
            
            {vocab_instruction}
            
            {examples_block}
            ---
            Now, process the following text:
            Input: "{chunk_text}"
            Output:
        """).strip()

    def repair_json_prompt(self, broken_json: str) -> str:
        """Assembles the JSON repair prompt from the external schema guidelines."""
        guidelines = self.prompt_data.get("extraction", {}).get("repair_guidelines", "Fix JSON formatting.")
        return dedent(f"""
            {guidelines}

            Broken Input:
            {broken_json}

            Fixed Output (JSON only):
        """).strip()
    
    def get_reasoning_intent_prompt(self) -> str:
        """Retrieves the intent analysis instructions from the domain schema."""
        return self.prompt_data.get("reasoning", {}).get(
            "intent_analysis_prompt", 
            "Identify entities and traversal intent."
        )

    def get_synthesis_instructions(self) -> str:
        """Joins synthesis guidelines into a formatted block for the final reasoning pass."""
        instructions = self.prompt_data.get("reasoning", {}).get("synthesis_instructions", [])
        return "\n".join([f"{i+1}. {inst}" for i, inst in enumerate(instructions)])