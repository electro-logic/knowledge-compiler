# FILE: reasoner.py
"""
Logic-driven reasoning engine performing dynamic multi-hop graph traversal.
v5.8: Implemented Consensus Pruning and Global Weighted Sorting for the PKG.
"""
import re
from typing import Any, List, Dict, Set, Tuple
from textwrap import dedent

class ReasoningEngine:
    def __init__(self, llm_client: Any, compiler: Any) -> None:
        self.llm = llm_client
        self.compiler = compiler
        self.max_chains_limit = 25
        self.similarity_threshold = 0.65
        self.min_consensus_threshold = 0.8 # v5.8: Ignore weak or unverified connections

    def ask(self, question: str, lexicon: str = "", strict_mode: bool = False) -> Dict[str, Any]:
        """
        Performs semantic search followed by weighted path traversal and consensus-based reasoning.
        """
        search_results = self.compiler.vector_store.search(query=question, top_k=12)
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

            # Utilize the new Best-First Search from SQLiteGraphStore
            paths = self.compiler.graph_store.find_paths(start_node_id=start_id, max_depth=3)
            
            # --- CONSENSUS PRUNING ---
            for path in paths:
                # Calculate average confidence weight for the entire causal chain
                avg_weight = sum(l['weight'] for l in path) / len(path)
                if avg_weight >= self.min_consensus_threshold:
                    multi_hop_chains.append(path)
                    for link in path:
                        node_ids_used.add(link['source'])
                        node_ids_used.add(link['target'])
                        edge_triples_used.add((link['source'], link['target']))

        if not multi_hop_chains and not node_details:
            return {"answer": "I cannot answer this based on the current graph.", "nodes": [], "edges": [], "mentions": []}

        # Global weighted sort to ensure high-consensus evidence appears first in context
        multi_hop_chains.sort(key=lambda p: (sum(l['weight'] for l in p) / len(p)), reverse=True)

        llm_context = self._format_multi_hop_context(node_details, multi_hop_chains)
        ui_chains_display = self._format_ui_chains(multi_hop_chains)
        
        prompt = self._build_prompt(question, llm_context, lexicon, strict_mode)

        try:
            raw_output = self.llm.generate(prompt, json_mode=False)
            think_content, final_response = self._split_thinking(raw_output)

            # Build final UI response with weights for transparency
            full_answer = f"### Consensus Chains Utilized:\n{ui_chains_display}\n\n---\n\n{final_response}"
            if think_content:
                full_answer = f"🤔 [NEURAL ARBITRATION]\n{think_content}\n\n✅ [FINAL ANSWER]\n{full_answer}"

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
        """Renders the top weighted chains for the user interface."""
        unique_chains: Set[str] = set()
        for chain in chains:
            if not chain: continue
            chain_str = f"[{chain[0]['source']}]"
            for link in chain:
                # Add weights to the UI rendering for user audit
                chain_str += f" → [{link['target']}] *(Wt: {link.get('weight', 1.0):.2f})*"
            unique_chains.add(chain_str)

        return "\n".join([f"- {c}" for c in sorted(list(unique_chains))[:12]])

    def _split_thinking(self, text: str) -> Tuple[str, str]:
        """Separates DeepSeek thinking blocks from the final generated answer."""
        think_match = re.search(r'<think>(.*?)</think>', text, flags=re.DOTALL | re.IGNORECASE)
        if think_match:
            thought = think_match.group(1).strip()
            answer = re.sub(r'<think>.*?</think>', '', text, flags=re.DOTALL | re.IGNORECASE).strip()
            return thought, answer
        return "", text

    def _format_multi_hop_context(self, node_details: Dict[str, Any], chains: List[List[Dict[str, Any]]]) -> str:
        """Prepares the high-density context block for the LLM reasoner."""
        output = ["--- NODE DEFINITIONS ---"]
        for node_id, context in node_details.items():
            node = context.get("node", {})
            node_type = context.get("type", "concept")
            node_name = node.get("name", node_id)
            if node_type == "pattern":
                output.append(f"PATTERN: [{node_id}] {node_name} - Prob: {node.get('problem')} | Sol: {node.get('solution')}")
            elif node_type == "failure":
                output.append(f"FAILURE: [{node_id}] {node_name} - Symptom: {node.get('symptom')} | Fix: {node.get('fix')}")
            else:
                output.append(f"CONCEPT: [{node_id}] {node_name} - {node.get('description', '')}")

        output.append("\n--- MULTI-HOP CAUSAL CHAINS (WITH CONSENSUS WEIGHTS) ---")
        unique_chains: Set[str] = set()
        for chain in chains:
            if not chain: continue
            chain_str = f"[{chain[0]['source']}]"
            for link in chain:
                # Inject weights and citations into the LLM context
                weight = link.get('weight', 1.0)
                cites = link.get('citation_count', 1)
                chain_str += f" --{link['relation']} (Wt: {weight:.2f}, Cites: {cites})--> [{link['target']}]"
            unique_chains.add(chain_str)

        for chain_str in sorted(list(unique_chains))[:self.max_chains_limit]:
            output.append(f"CHAIN: {chain_str}")

        return "\n".join(output)

    def _build_prompt(self, question: str, context: str, lexicon: str, strict_mode: bool) -> str:
        """Constructs the instruction set for neuro-symbolic arbitration."""
        lexicon_instr = f"\nStandard Terminology:\n{lexicon}\n" if lexicon else ""
        strict_instructions = "\n6. STRICT PROVENANCE: Every sentence MUST end with a citation to the specific Node ID.\n" if strict_mode else ""

        return dedent(f"""
            Task: Answer the hardware engineering question using ONLY the provided Knowledge Graph paths.
            {lexicon_instr}

            Contextual Multi-Hop Graph Chains & Node Definitions:
            {context}

            Question: {question}

            Instructions:
            1. Your ONLY source of truth is the context above.
            2. Follow causal logic step-by-step.
            3. NEURAL CONSENSUS: You will see (Wt: X, Cites: Y) on edges. Higher weights indicate strong industry consensus. 
            4. You MUST favor paths with higher weights and explicitly explain conflicts (e.g., ASIC vs. FPGA) based on these weights.{strict_instructions}

            Response:
        """)