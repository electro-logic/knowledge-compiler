"""
Modular Reasoning Engine for Knowledge Compiler v6.3.
v6.3: Implements consensus-aware synthesis using multi-source metadata.
"""
import json
import logging
from typing import Dict, Any, List, Set

class ReasoningEngine:
    def __init__(self, llm_client: Any, compiler: Any, prompt_manager: Any) -> None:
        self.llm_client = llm_client
        self.compiler = compiler
        self.prompts = prompt_manager
        self.graph_store = compiler.graph_store
        self.vector_store = compiler.vector_store
        self.logger = logging.getLogger("ReasoningEngine")
        self.max_depth: int = 3
        self.weight_decay: float = 0.85

    def ask(self, query: str, lexicon: str = "", **kwargs) -> Dict[str, Any]:
        """Executes a multi-hop graph walk with Source-Normalized Consensus awareness."""
        analysis = self._analyze_query(query)
        entities = analysis.get("entities", [])
        intent = analysis.get("intent", "both")
        
        # 1. HYBRID ENTRY POINT RETRIEVAL
        entry_node_ids = self._get_entry_nodes(entities, query)
        if not entry_node_ids:
            return {"answer": "Insufficient knowledge coverage.", "nodes": [], "edges": []}

        # 2. INTENT-AWARE GRAPH WALK
        subgraph = self.graph_store.get_decayed_subgraph(
            start_node_ids=list(entry_node_ids),
            max_depth=self.max_depth,
            decay_factor=self.weight_decay,
            direction=intent
        )
        
        nodes = subgraph.get("nodes", [])
        edges = subgraph.get("edges", [])
        
        if not nodes:
            return {"answer": "No causal pathways found.", "nodes": list(entry_node_ids), "edges": []}

        # 3. CONTEXTUAL SYNTHESIS (Consensus-Aware)
        context_block = self._format_consensus_context(nodes, edges)
        synthesis_rules = self.prompts.get_synthesis_instructions()
        
        reasoning_prompt = (
            f"Knowledge Graph Context (Consensus-Weighted):\n{context_block}\n\n"
            f"User Query: {query}\n\n"
            f"Instructions:\n{synthesis_rules}"
        )

        answer = self.llm_client.generate(reasoning_prompt, json_mode=False)
        
        return {
            "answer": answer,
            "nodes": [n["id"] for n in nodes],
            "edges": [[e["source"], e["target"]] for e in edges],
            "mentions": list(entry_node_ids),
            "intent": intent
        }

    def _get_entry_nodes(self, entities: List[str], query: str) -> Set[str]:
        """Priority-based retrieval of graph entry points."""
        entry_ids: Set[str] = set()
        for entity in entities:
            hits = self.vector_store.search(entity, top_k=2, apply_boosting=True)
            for hit in hits: entry_ids.add(hit["id"])
        
        if not entry_ids:
            global_hits = self.vector_store.search(query, top_k=3, apply_boosting=False)
            for hit in global_hits: entry_ids.add(hit["id"])
        return entry_ids

    def _format_consensus_context(self, nodes: List[Dict[str, Any]], edges: List[Dict[str, Any]]) -> str:
        """Serializes graph with multi-source consensus metadata for the LLM."""
        lines = ["--- ENTITIES ---"]
        node_map = {}
        for n in nodes:
            n_id = n.get("id")
            name = n.get("name", n_id)
            desc = n.get("description") or n.get("problem") or "No description available."
            node_map[n_id] = name
            lines.append(f"[{n_id}] {name}: {desc}")
            
        lines.append("\n--- CAUSAL PATHWAYS (Consensus Verified) ---")
        for e in edges:
            src_n = node_map.get(e["source"], e["source"])
            tgt_n = node_map.get(e["target"], e["target"])
            
            # Extract source file count for arbitration
            sources = json.loads(e.get("source_files", "[]"))
            source_count = len(sources)
            consensus_label = "HIGH CONSENSUS" if source_count > 1 else "SINGLE SOURCE"
            
            lines.append(
                f"({src_n}) --[{e['relation']}]--> ({tgt_n}) | "
                f"Weight: {e.get('decayed_weight', 1.0):.2f} | "
                f"Sources: {source_count} ({consensus_label}) | "
                f"Reasoning: {e.get('reasoning', '')}"
            )
            
        return "\n".join(lines)

    def _analyze_query(self, query: str) -> Dict[str, Any]:
        """Identifies intent and entities via prompt manager."""
        prompt = f"{self.prompts.get_reasoning_intent_prompt()}\nQuery: {query}"
        try:
            response = self.llm_client.generate(prompt, json_mode=True)
            return json.loads(response) if isinstance(response, str) else response
        except Exception:
            return {"entities": [], "intent": "both"}