"""
Synthesizes structured graph context into human-readable answers.
Acts as the final intelligence layer, querying the compiler and prompting the LLM.
"""

import json
from typing import Dict, Any

from llm_client import LLMClient
from pipeline.compile import KnowledgeCompiler


class ReasoningError(Exception):
    """Custom exception for failures within the reasoning engine."""
    pass


class ReasoningEngine:
    def __init__(self, llm_client: LLMClient, compiler: KnowledgeCompiler) -> None:
        self.llm = llm_client
        self.compiler = compiler

    def ask(self, user_question: str) -> str:
        """
        Retrieves graph context for a question and generates an LLM-synthesized answer.
        """
        try:
            retrieval_results = self.compiler.query(user_question)
            
            if not isinstance(retrieval_results, dict) or "message" in retrieval_results:
                return "I do not have enough structured knowledge to answer this question."

            context_payload = self._format_context(retrieval_results)
            prompt = self._build_prompt(user_question, context_payload)
            
            return self.llm.generate(prompt)
            
        except Exception as error:
            raise ReasoningError(f"Failed to generate reasoning response: {error}") from error

    def _format_context(self, raw_results: Dict[str, Any]) -> str:
        """
        Strips unnecessary vector scores to save context window and formats as JSON.
        """
        clean_context: Dict[str, Any] = {}
        
        for node_id, data in raw_results.items():
            if "graph_context" in data and data["graph_context"]:
                clean_context[node_id] = data["graph_context"]
                
        return json.dumps(clean_context, indent=2)

    def _build_prompt(self, question: str, context_str: str) -> str:
        """
        Constructs the strict synthesis prompt enforcing citations and graph adherence.
        """
        return f"""
        You are an expert technical system. 
        Answer the user's question using ONLY the provided structured graph knowledge.

        GRAPH KNOWLEDGE:
        {context_str}

        RULES:
        1. Base your answer strictly on the provided nodes, failures, patterns, and their relationships.
        2. If the answer cannot be deduced from the graph, explicitly state "I lack the knowledge to answer this."
        3. You MUST cite your sources by appending the exact node ID in brackets (e.g., [concept_metastability] or [failure_fifo_failure]).
        4. Focus heavily on failure modes and patterns if they are relevant to the question.
        5. Do not include conversational filler; output only the technical answer.

        USER QUESTION: 
        {question}

        ANSWER:
        """