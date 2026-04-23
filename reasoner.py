"""
Logic-driven reasoning engine that performs multi-hop graph traversal.
v5.0: Implemented True Multi-Hop Causal Chain Extraction.
"""
import re
from typing import Any, List, Dict
from textwrap import dedent

class ReasoningEngine:
    def __init__(self, llm_client: Any, compiler: Any) -> None:
        self.llm = llm_client
        self.compiler = compiler

    def ask(self, question: str, lexicon: str = "") -> str:
        """Performs semantic expansion, extracts multi-hop chains, and generates an answer."""
        # 1. Semantic Search: Find the entry points in Qdrant
        search_results = self.compiler.vector_store.search(query=question, top_k=5)
        
        if not search_results:
            return "I cannot answer this based on the current graph."

        # 2. Multi-Hop Traversal: Trace the chains in SQLite
        multi_hop_chains = []
        node_details = {}
        
        for hit in search_results:
            start_id = hit["id"]
            # Fetch the actual node metadata to provide context
            context = self.compiler.graph_store.get_concept_context(start_id)
            if context and "node" in context:
                node_details[start_id] = context
            
            # Use your existing find_paths method to go 3 hops deep!
            paths = self.compiler.graph_store.find_paths(start_node_id=start_id, max_depth=3)
            for path in paths:
                multi_hop_chains.append(path)

        if not multi_hop_chains and not node_details:
             return "I cannot answer this based on the current graph."

        formatted_context = self._format_multi_hop_context(node_details, multi_hop_chains)
        lexicon_instr = f"\nStandard Terminology:\n{lexicon}\n" if lexicon else ""

        prompt = dedent(f"""
            Task: Answer the hardware engineering question using ONLY the provided Knowledge Graph paths.

            {lexicon_instr}
            Contextual Multi-Hop Graph Chains & Node Definitions:
            {formatted_context}

            Question: {question}

            Instructions:
            1. You are a strict Knowledge Graph reader. Your ONLY source of truth is the context above.
            2. Start your response by listing the "Causal Chains utilized".
            3. Do NOT use outside knowledge. If the provided chains do not physically connect the concepts, explicitly state: "I cannot answer this based on the current graph."
            4. Follow the causal chains to answer the question logically (e.g., A causes B, which is fixed by C).
            5. Output plain text paragraphs ONLY.
            Response:
        """)
        
        raw_answer = self.llm.generate(prompt, json_mode=False)

        # --- "THINKING" MODEL PARSER ---
        think_match = re.search(r'<think>(.*?)</think>', raw_answer, flags=re.DOTALL | re.IGNORECASE)
        if think_match:
            think_content = think_match.group(1).strip()
            final_answer = re.sub(r'<think>.*?</think>', '', raw_answer, flags=re.DOTALL | re.IGNORECASE).strip()
            return f"🤔 [INTERNAL THOUGHT PROCESS]\n{think_content}\n\n✅ [FINAL ANSWER]\n{final_answer}"
            
        return raw_answer

    def _format_multi_hop_context(self, node_details: Dict[str, Any], chains: List[List[Dict[str, Any]]]) -> str:
        """Formats the definitions and the multi-hop chains for the LLM."""
        output = ["--- NODE DEFINITIONS ---"]
        
        # 1. Print definitions of the entry points
        for node_id, context in node_details.items():
            node = context.get("node", {})
            node_type = context.get("type", "concept")
            node_name = node.get("name", node_id)
            
            if node_type == "pattern":
                output.append(f"PATTERN: [{node_name}] - Problem: {node.get('problem')} | Solution: {node.get('solution')}")
            elif node_type == "failure":
                output.append(f"FAILURE: [{node_name}] - Symptom: {node.get('symptom')} | Fix: {node.get('fix')}")
            else:
                output.append(f"CONCEPT: [{node_name}] - {node.get('description', '')}")

        output.append("\n--- MULTI-HOP CAUSAL CHAINS ---")
        
        # 2. Print the continuous chains (A -> B -> C)
        unique_chains = set()
        for chain in chains:
            if not chain: continue
            
            # Build string like: [Node A] --causes--> [Node B] --prevents--> [Node C]
            chain_str = f"[{chain[0]['source']}]"
            for link in chain:
                chain_str += f" --{link['relation']}--> [{link['target']}]"
            
            unique_chains.add(chain_str)
            
        for chain_str in unique_chains:
            output.append(f"CHAIN: {chain_str}")
            
        return "\n".join(output)