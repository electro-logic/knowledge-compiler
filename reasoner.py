"""
Modular Reasoning Engine for Knowledge Compiler v6.1.
v6.1 Patch: Restored compatibility with CLI runner kwargs and improved intent logging.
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

    def _analyze_query(self, query: str) -> Dict[str, Any]:
        """Analyzes intent using domain-specific instructions from prompt_manager."""
        base_prompt = self.prompts.get_reasoning_intent_prompt()
        prompt = (
            f"{base_prompt}\n\n"
            "Output ONLY valid JSON. Example: {\"entities\": [\"example\"], \"intent\": \"backward\"}\n"
            f"Query: {query}"
        )
        try:
            response_text = self.llm_client.generate(prompt, json_mode=True).strip()
            # Clean possible markdown formatting
            if "```" in response_text:
                response_text = response_text.split("```")[1].replace("json", "").strip()
                
            data = json.loads(response_text)
            print(f"[REASONER] Intent: {data.get('intent', 'both')} | Entities: {data.get('entities', [])}")
            return data
        except Exception as error:
            self.logger.warning(f"Intent analysis failed: {error}. Falling back to 'both'.")
            return {"entities": [], "intent": "both"}

    def ask(self, query: str, lexicon: str = "", **kwargs) -> Dict[str, Any]:
        """
        Executes a multi-hop graph walk with Hybrid Entry Point fallback.
        v6.1: Added **kwargs to handle legacy 'strict_mode' from CLI runner.
        """
        analysis = self._analyze_query(query)
        entities = analysis.get("entities", [])
        intent = analysis.get("intent", "both")
        
        # 1. HYBRID ENTRY POINT RETRIEVAL
        entry_node_ids: Set[str] = set()
        
        # Priority A: Precision Entity Lookup
        for entity in entities:
            hits = self.vector_store.search(entity, top_k=2, apply_boosting=True)
            for hit in hits: entry_node_ids.add(hit["id"])
        
        # Priority B: Global Vector Fallback
        if not entry_node_ids:
            self.logger.info("[REASONER] Precision entities found no hits. Falling back to global search.")
            global_hits = self.vector_store.search(query, top_k=3, apply_boosting=False)
            for hit in global_hits: entry_node_ids.add(hit["id"])

        if not entry_node_ids:
            return {"answer": "Insufficient knowledge coverage.", "nodes": [], "edges": []}

        # 2. Intent-Aware Graph Walk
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

        # 3. Contextual Synthesis using External Guidelines
        context_block = self._format_context(nodes, edges)
        synthesis_rules = self.prompts.get_synthesis_instructions()
        
        reasoning_prompt = (
            f"Knowledge Graph Context:\n{context_block}\n\n"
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

    def _format_context(self, nodes: List[Dict[str, Any]], edges: List[Dict[str, Any]]) -> str:
        """Serializes the graph neighborhood for LLM processing."""
        lines = ["--- ENTITIES ---"]
        node_map = {}
        for n in nodes:
            n_id, name = n.get("id"), n.get("name", n.get("id"))
            desc = n.get("description") or n.get("problem") or "Metadata unavailable."
            node_map[n_id] = name
            lines.append(f"[{n_id}] {name}: {desc}")
            
        lines.append("\n--- CAUSAL PATHWAYS ---")
        for e in edges:
            src_n = node_map.get(e["source"], e["source"])
            tgt_n = node_map.get(e["target"], e["target"])
            lines.append(f"({src_n}) --[{e['relation']}]--> ({tgt_n}) | Weight: {e.get('decayed_weight', 1.0):.2f}")
            
        return "\n".join(lines)