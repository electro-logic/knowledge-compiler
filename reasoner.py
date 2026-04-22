"""
Reasoning Engine that uses Multi-Hop Graph Traversal to answer complex queries.
"""

from typing import Any, List, Dict

class ReasoningEngine:
    def __init__(self, llm_client: Any, compiler: Any) -> None:
        self.llm = llm_client
        self.compiler = compiler

    def _format_context(self, context: List[Dict[str, Any]]) -> str:
        formatted = []
        for item in context:
            node_name = item["entry_node"].get("name", "Unknown")
            formatted.append(f"Primary Concept: {node_name}")
            
            for path in item.get("paths", []):
                # Format path as: [Node A] --relation--> [Node B]
                chain = " -> ".join([f"[{e['source']}] --{e['relation']}--> [{e['target']}]" for e in path])
                formatted.append(f"  Reasoning Path: {chain}")
        return "\n".join(formatted)

    def ask(self, question: str) -> str:
        # Retrieve multi-hop graph context
        context_data = self.compiler.vector_store.semantic_expand(
            query=question, 
            graph_store=self.compiler.graph_store
        )
        
        context_str = self._format_context(context_data)
        
        prompt = f"""
            You are a Hardware Engineering Reasoning Engine. 
            Use the following logical paths from the Knowledge Graph to answer the user question.
            
            Knowledge Graph Paths:
            {context_str}
            
            Question: {question}
            
            Instructions:
            1. Trace the logical paths provided to form your answer.
            2. STRICT REQUIREMENT: Base your answer STRICTLY on the provided Knowledge Graph Paths. DO NOT use external pre-trained knowledge. DO NOT invent acronyms (like ACLK/SCLK) unless they are in the context.
            3. Cite the node IDs in brackets, e.g., [concept_metastability].
            4. If the provided paths do not contain the answer, explicitly state: "I cannot answer this based on the current graph."
        """
        # Turn OFF json_mode so the model can write natural paragraphs
        return self.llm.generate(prompt, json_mode=False)