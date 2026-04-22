"""
Logic-driven reasoning engine that performs multi-hop graph traversal.
Streamlined in v3.3 to fix JSON Bleed and improve path synthesis.
"""

from typing import Any, List, Dict
from textwrap import dedent


class ReasoningEngine:
    def __init__(self, llm_client: Any, compiler: Any) -> None:
        self.llm = llm_client
        self.compiler = compiler

    def ask(self, question: str) -> str:
        """Performs semantic expansion and generates an answer grounded in graph paths."""
        # 1. Retrieve the multi-hop context from the graph
        context_data = self.compiler.vector_store.semantic_expand(question, top_k=10)
        
        if not context_data:
            return "I cannot answer this based on the current graph."

        # 2. Format the context into a concise path-based representation
        formatted_context = self._format_context_v31(context_data)

        # 3. Generate the response using a synthesis-friendly prompt
        prompt = dedent(f"""
            Task: Answer the hardware engineering question using the provided Knowledge Graph paths as your absolute foundation.
            
            Contextual Graph Paths:
            {formatted_context}
            
            Question: {question}
            
            Instructions:
            1. Start your response by explicitly listing the "Paths utilized" in [A] --relation--> [B] format.
            2. Synthesize an explanation using the graph concepts. You may use your internal hardware engineering knowledge to explain *how* these nodes interact, but you MUST NOT contradict the provided paths.
            3. If the paths are completely irrelevant, state "I cannot answer this based on the current graph."
            4. Keep the explanation technical, authoritative, and concise.
            5. CRITICAL: Output your final response in plain text paragraphs ONLY. DO NOT output JSON. Do not include brackets like {{}} around your answer.
            
            Response:
        """)

        # FIXED: Explicitly disable json_mode which defaults to True in llm_client.py
        return self.llm.generate(prompt, json_mode=False)

    def _format_context_v31(self, context_list: List[Dict[str, Any]]) -> str:
        """
        Transforms graph data into concise [Source] --relation--> [Target] strings.
        """
        path_strings = []
        for item in context_list:
            node = item.get("node", {})
            node_name = node.get("name", "Unknown")
            node_desc = node.get("description", "")
            
            path_strings.append(f"CONCEPT: [{node_name}] - {node_desc}")
            
            for rel in item.get("relationships", []):
                target = rel.get("target", "Unknown")
                relation = rel.get("relation", "relates_to")
                path_strings.append(f"PATH: [{node_name}] --{relation}--> [{target}]")
        
        return "\n".join(dict.fromkeys(path_strings))