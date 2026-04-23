"""
Logic-driven reasoning engine that performs multi-hop graph traversal.
v3.5: Added Lexicon injection and rich usage context.
"""
from typing import Any, List, Dict
from textwrap import dedent
import re

class ReasoningEngine:
    def __init__(self, llm_client: Any, compiler: Any) -> None:
        self.llm = llm_client
        self.compiler = compiler

    def ask(self, question: str, lexicon: str = "") -> str:
        """Performs semantic expansion and generates an answer grounded in graph paths."""
        context_data = self.compiler.vector_store.semantic_expand(
            query=question, 
            graph_store=self.compiler.graph_store, 
            top_k=10
        )
        
        if not context_data:
            return "I cannot answer this based on the current graph."

        formatted_context = self._format_context_v34(context_data)
        lexicon_instr = f"\nStandard Terminology:\n{lexicon}\n" if lexicon else ""

        prompt = dedent(f"""
            Task: Answer the hardware engineering question using ONLY the provided Knowledge Graph paths.

            {lexicon_instr}
            Contextual Graph Paths & Usage Context:
            {formatted_context}

            Question: {question}

            Instructions:
            1. You are a strict Knowledge Graph reader. Your ONLY source of truth is the context above.
            2. Start your response by listing the "Paths utilized".
            3. Do NOT use outside knowledge. If the provided paths do not physically connect the concepts, explicitly state: "I cannot answer this based on the current graph."
            4. If a Pattern or Failure is utilized, incorporate its specific Problem/Solution or Symptom/Fix.
            5. Output plain text paragraphs ONLY.
            Response:
        """)
        
        raw_answer = self.llm.generate(prompt, json_mode=False)

        # --- "THINKING" MODEL PARSER ---
        # Detects if the model used <think> tags and formats them beautifully
        think_match = re.search(r'<think>(.*?)</think>', raw_answer, flags=re.DOTALL | re.IGNORECASE)
        
        if think_match:
            think_content = think_match.group(1).strip()
            # Remove the think block from the final answer text
            final_answer = re.sub(r'<think>.*?</think>', '', raw_answer, flags=re.DOTALL | re.IGNORECASE).strip()
            
            return f"🤔 [INTERNAL THOUGHT PROCESS]\n{think_content}\n\n✅ [FINAL ANSWER]\n{final_answer}"
            
        return raw_answer

    def _format_context_v34(self, context_list: List[Dict[str, Any]]) -> str:
        """Transforms graph data into concise strings with usage context."""
        path_strings = []
        for item in context_list:
            node = item.get("node", {})
            node_type = item.get("type", "concept")
            node_name = node.get("name", "Unknown")
            
            if node_type == "pattern":
                detail = f"PATTERN: [{node_name}] - Problem: {node.get('problem')} | Solution: {node.get('solution')}"
            elif node_type == "failure":
                detail = f"FAILURE: [{node_name}] - Symptom: {node.get('symptom')} | Fix: {node.get('fix')}"
            else:
                detail = f"CONCEPT: [{node_name}] - {node.get('description', '')}"
            
            path_strings.append(detail)
            for rel in item.get("relationships", []):
                path_strings.append(f"PATH: [{node_name}] --{rel.get('relation')}--> [{rel.get('target')}]")
                
        return "\n".join(dict.fromkeys(path_strings))