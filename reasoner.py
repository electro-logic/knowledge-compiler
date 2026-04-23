"""
Logic-driven reasoning engine performing dynamic multi-hop graph traversal.
Implements threshold-based retrieval and context-window bounding.
"""
import re
from typing import Any, List, Dict, Set
from textwrap import dedent

class ReasoningEngine:
    def __init__(self, llm_client: Any, compiler: Any) -> None:
        self.llm = llm_client
        self.compiler = compiler
        self.max_chains_limit = 20
        self.similarity_threshold = 0.65

    def ask(self, question: str, lexicon: str = "", strict_mode: bool = False) -> str:
        search_results = self.compiler.vector_store.search(query=question, top_k=10)
        if not search_results:
            return "I cannot answer this based on the current graph."

        valid_hits = [hit for hit in search_results if hit.get("score", 0.0) >= self.similarity_threshold]
        if not valid_hits:
            valid_hits = search_results[:3]

        multi_hop_chains = []
        node_details = {}

        for hit in valid_hits:
            start_id = hit["id"]
            context = self.compiler.graph_store.get_concept_context(start_id)
            if context and "node" in context:
                node_details[start_id] = context

            paths = self.compiler.graph_store.find_paths(start_node_id=start_id, max_depth=3)
            multi_hop_chains.extend(paths)

        if not multi_hop_chains and not node_details:
            return "I cannot answer this based on the current graph."

        formatted_context = self._format_multi_hop_context(node_details, multi_hop_chains)
        prompt = self._build_prompt(question, formatted_context, lexicon, strict_mode)

        try:
            raw_answer = self.llm.generate(prompt, json_mode=False)
            return self._parse_thinking_output(raw_answer)
        except Exception as error:
            return f"Reasoning failed: {str(error)}"

    def _format_multi_hop_context(self, node_details: Dict[str, Any], chains: List[List[Dict[str, Any]]]) -> str:
        output = ["--- NODE DEFINITIONS ---"]
        for node_id, context in node_details.items():
            node = context.get("node", {})
            node_type = context.get("type", "concept")
            node_name = node.get("name", node_id)
            if node_type == "pattern":
                output.append(f"PATTERN: [{node_id}] {node_name} - Problem: {node.get('problem')} | Solution: {node.get('solution')}")
            elif node_type == "failure":
                output.append(f"FAILURE: [{node_id}] {node_name} - Symptom: {node.get('symptom')} | Fix: {node.get('fix')}")
            else:
                output.append(f"CONCEPT: [{node_id}] {node_name} - {node.get('description', '')}")

        output.append("\n--- MULTI-HOP CAUSAL CHAINS ---")
        unique_chains: Set[str] = set()
        for chain in chains:
            if not chain:
                continue
            chain_str = f"[{chain[0]['source']}]"
            for link in chain:
                chain_str += f" --{link['relation']}--> [{link['target']}]"
            unique_chains.add(chain_str)

        sorted_chains = sorted(list(unique_chains))
        bounded_chains = sorted_chains[:self.max_chains_limit]

        for chain_str in bounded_chains:
            output.append(f"CHAIN: {chain_str}")

        if len(sorted_chains) > self.max_chains_limit:
            output.append(f"... (Truncated {len(sorted_chains) - self.max_chains_limit} lower-priority chains to maintain LLM focus)")

        return "\n".join(output)

    def _build_prompt(self, question: str, context: str, lexicon: str, strict_mode: bool) -> str:
        lexicon_instr = f"\nStandard Terminology:\n{lexicon}\n" if lexicon else ""
        strict_instructions = ""
        if strict_mode:
            strict_instructions = (
                "\n6. STRICT PROVENANCE: Every single sentence in your final answer MUST end with a citation to the specific Node ID or Chain that provided the information.\n"
                "   Format: (Source: [node_id]) or (Source: CHAIN).\n"
                "   Example: Metastability occurs when timing constraints are violated (Source: [concept_metastability]).\n"
                "   Any sentence without a citation is strictly forbidden."
            )

        return dedent(f"""
            Task: Answer the hardware engineering question using ONLY the provided Knowledge Graph paths.

            {lexicon_instr}
            Contextual Multi-Hop Graph Chains & Node Definitions:
            {context}

            Question: {question}

            Instructions:
            1. You are a strict Knowledge Graph reader. Your ONLY source of truth is the context above.
            2. Start your response by listing the "Causal Chains utilized".
            3. Do NOT use outside knowledge. If the provided chains do not physically connect the concepts, explicitly state: "I cannot answer this based on the current graph."
            4. Follow the causal chains to answer the question logically.
            5. Output plain text paragraphs ONLY.{strict_instructions}
            Response:
        """)

    def _parse_thinking_output(self, raw_answer: str) -> str:
        think_match = re.search(r'<think>(.*?)</think>', raw_answer, flags=re.DOTALL | re.IGNORECASE)
        if think_match:
            think_content = think_match.group(1).strip()
            final_answer = re.sub(r'<think>.*?</think>', '', raw_answer, flags=re.DOTALL | re.IGNORECASE).strip()
            return f"🤔 [INTERNAL THOUGHT PROCESS]\n{think_content}\n\n✅ [FINAL ANSWER]\n{final_answer}"
        return raw_answer