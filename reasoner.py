"""
Logic-driven reasoning engine performing dynamic multi-hop graph traversal.
v5.7: Upgraded to Neuro-Symbolic Consensus Engine. Prompts the LLM with edge weights and citations.
"""
import re
from typing import Any, List, Dict, Set, Tuple
from textwrap import dedent

class ReasoningEngine:
    def __init__(self, llm_client: Any, compiler: Any) -> None:
        self.llm = llm_client
        self.compiler = compiler
        self.max_chains_limit = 20
        self.similarity_threshold = 0.65

    def ask(self, question: str, lexicon: str = "", strict_mode: bool = False) -> Dict[str, Any]:
        search_results = self.compiler.vector_store.search(query=question, top_k=10)
        if not search_results:
            return {"answer": "I cannot answer this based on the current graph.", "nodes": [], "edges": [], "mentions": []}

        valid_hits = [hit for hit in search_results if hit.get("score", 0.0) >= self.similarity_threshold]
        if not valid_hits:
            valid_hits = search_results[:3]

        multi_hop_chains = []
        node_details = {}
        node_ids_used: Set[str] = set()
        edge_triples_used: Set[Tuple[str, str]] = set()

        for hit in valid_hits:
            start_id = hit["id"]
            node_ids_used.add(start_id)
            context = self.compiler.graph_store.get_concept_context(start_id)
            if context and "node" in context:
                node_details[start_id] = context

            paths = self.compiler.graph_store.find_paths(start_node_id=start_id, max_depth=3)
            multi_hop_chains.extend(paths)

            for path in paths:
                for link in path:
                    node_ids_used.add(link['source'])
                    node_ids_used.add(link['target'])
                    edge_triples_used.add((link['source'], link['target']))

        if not multi_hop_chains and not node_details:
            return {"answer": "I cannot answer this based on the current graph.", "nodes": [], "edges": [], "mentions": []}

        llm_context = self._format_multi_hop_context(node_details, multi_hop_chains)
        ui_chains_display = self._format_ui_chains(multi_hop_chains)
        
        prompt = self._build_prompt(question, llm_context, lexicon, strict_mode)

        try:
            raw_output = self.llm.generate(prompt, json_mode=False)
            think_content, final_response = self._split_thinking(raw_output)

            full_answer = f"### Consensus Chains Utilized:\n{ui_chains_display}\n\n---\n\n{final_response}"
            if think_content:
                full_answer = f"🤔 [INTERNAL NEURAL ARBITRATION]\n{think_content}\n\n✅ [FINAL ANSWER]\n{full_answer}"

            mentions = list(set(re.findall(r"\[(concept_[^\]]+|pattern_[^\]]+|fail_[^\]]+)\]", full_answer)))

            return {
                "answer": full_answer,
                "nodes": list(node_ids_used),
                "edges": list(edge_triples_used),
                "mentions": mentions
            }
        except Exception as error:
            return {"answer": f"Reasoning failed: {str(error)}", "nodes": [], "edges": [], "mentions": []}

    def _format_ui_chains(self, chains: List[List[Dict[str, Any]]]) -> str:
        unique_chains: Set[str] = set()
        for chain in chains:
            if not chain: continue
            chain_str = f"[{chain[0]['source']}]"
            for link in chain:
                # NEW: Add weights to the UI rendering
                weight = link.get('weight', 1.0)
                cites = link.get('citation_count', 1)
                chain_str += f" → [{link['target']}] *(Wt: {weight:.2f}, Cites: {cites})*"
            unique_chains.add(chain_str)

        sorted_list = sorted(list(unique_chains))[:10]
        return "\n".join([f"- {c}" for c in sorted_list])

    def _split_thinking(self, text: str) -> Tuple[str, str]:
        think_match = re.search(r'<think>(.*?)</think>', text, flags=re.DOTALL | re.IGNORECASE)
        if think_match:
            thought = think_match.group(1).strip()
            answer = re.sub(r'<think>.*?</think>', '', text, flags=re.DOTALL | re.IGNORECASE).strip()
            return thought, answer
        return "", text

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

        output.append("\n--- MULTI-HOP CAUSAL CHAINS (WITH NEURAL WEIGHTS) ---")
        unique_chains: Set[str] = set()
        for chain in chains:
            if not chain: continue
            chain_str = f"[{chain[0]['source']}]"
            for link in chain:
                # NEW: Inject weights into the LLM context!
                weight = link.get('weight', 1.0)
                cites = link.get('citation_count', 1)
                chain_str += f" --{link['relation']} (Wt: {weight:.2f}, Cites: {cites})--> [{link['target']}]"
            unique_chains.add(chain_str)

        sorted_chains = sorted(list(unique_chains))
        for chain_str in sorted_chains[:self.max_chains_limit]:
            output.append(f"CHAIN: {chain_str}")

        return "\n".join(output)

    def _build_prompt(self, question: str, context: str, lexicon: str, strict_mode: bool) -> str:
        lexicon_instr = f"\nStandard Terminology:\n{lexicon}\n" if lexicon else ""
        strict_instructions = ""
        if strict_mode:
            strict_instructions = (
                "\n6. STRICT PROVENANCE: Every sentence MUST end with a citation to the specific Node ID.\n"
            )

        return dedent(f"""
            Task: Answer the hardware engineering question using ONLY the provided Knowledge Graph paths.
            {lexicon_instr}

            Contextual Multi-Hop Graph Chains & Node Definitions:
            {context}

            Question: {question}

            Instructions:
            1. You are a strict Knowledge Graph reader. Your ONLY source of truth is the context above.
            2. Do NOT use outside knowledge. If paths do not exist, state: "I cannot answer this based on the current graph."
            3. Follow causal logic step-by-step.
            4. Output plain text paragraphs ONLY.
            5. NEURAL CONSENSUS (CRITICAL): You will see (Wt: X, Cites: Y) on edges. Higher weights indicate strong industry consensus. If multiple paths contradict each other, you MUST favor the path with the highest weight and explicitly explain the consensus to the user.{strict_instructions}

            Response:
        """)