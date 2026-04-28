"""
Consensus-Aware Reasoning Engine for Knowledge Compiler v6.4.
v6.4: Added Consensus-Boosted Retrieval and Natural Language Context flattening.
"""
import json
import logging
import math
from typing import Dict, Any, List, Set, Tuple

class ReasoningEngine:
    def __init__(self, llm_client: Any, compiler: Any, prompt_manager: Any) -> None:
        self.llm_client = llm_client
        self.compiler = compiler
        self.prompts = prompt_manager
        self.graph_store = compiler.graph_store
        self.vector_store = compiler.vector_store
        self.logger = logging.getLogger("ReasoningEngine")
        
        # Performance Tuning Parameters
        self.max_depth: int = 4  # Increased to reach TMR (3-4 hops)
        self.weight_decay: float = 0.90 # Higher retention for multi-hop truths
        self.top_k_candidates: int = 12 # Widen search net before consensus filtering

    def ask(self, query: str, lexicon: str = "", **kwargs) -> Dict[str, Any]:
        """Executes intent-aware graph traversal with consensus-boosted retrieval."""
        analysis = self._analyze_query(query)
        entities = analysis.get("entities", [])
        intent = analysis.get("intent", "both")
        
        # 1. CONSENSUS-BOOSTED RETRIEVAL
        entry_node_ids = self._get_consensus_boosted_nodes(entities, query)
        if not entry_node_ids:
            return {"answer": "Insufficient knowledge coverage for this query.", "nodes": [], "edges": []}

        # 2. OPTIMIZED GRAPH WALK
        subgraph = self.graph_store.get_decayed_subgraph(
            start_node_ids=list(entry_node_ids),
            max_depth=self.max_depth,
            decay_factor=self.weight_decay,
            direction=intent
        )
        
        nodes = subgraph.get("nodes", [])
        edges = subgraph.get("edges", [])
        
        if not nodes:
            return {"answer": "No causal pathways identified in the graph.", "nodes": list(entry_node_ids), "edges": []}

        # 3. NATURAL LANGUAGE SYNTHESIS
        context_block = self._format_consensus_context(nodes, edges)
        synthesis_rules = self.prompts.get_synthesis_instructions()
        
        reasoning_prompt = (
            f"### HARDWARE KNOWLEDGE CONTEXT (Consensus-Weighted)\n{context_block}\n\n"
            f"### USER QUERY\n{query}\n\n"
            f"### REASONING GUIDELINES\n{synthesis_rules}\n"
            f"Note: Prioritize facts with HIGH CONSENSUS labels. If a pattern like TMR is found, explain its tradeoffs."
        )

        answer = self.llm_client.generate(reasoning_prompt, json_mode=False)
        
        return {
            "answer": answer,
            "nodes": [n["id"] for n in nodes],
            "edges": [[e["source"], e["target"]] for e in edges],
            "mentions": list(entry_node_ids),
            "intent": intent
        }

    def _get_consensus_boosted_nodes(self, entities: List[str], query: str) -> Set[str]:
        """Fetches candidates via vector search and re-ranks them by graph consensus weight."""
        candidates: List[Dict[str, Any]] = []
        search_targets = entities if entities else [query]
        
        for target in search_targets:
            # Widen the initial net
            hits = self.vector_store.search(target, top_k=self.top_k_candidates)
            candidates.extend(hits)
            
        if not candidates: return set()

        # Re-rank based on graph evidence (Consensus Score)
        scored_ids: List[Tuple[str, float]] = []
        seen = set()
        
        for cand in candidates:
            node_id = cand["id"]
            if node_id in seen: continue
            seen.add(node_id)
            
            # Fetch connectivity stats for this node
            # We use citation counts and edge weights to verify "Truth Density"
            stats = self._get_node_consensus_metrics(node_id)
            
            # Final Score = (Vector Similarity * 0.4) + (Consensus Metric * 0.6)
            consensus_score = (cand.get("score", 0.5) * 0.4) + (stats * 0.6)
            scored_ids.append((node_id, consensus_score))
            
        # Return top 5 most reliable "Consensus Anchor" nodes
        scored_ids.sort(key=lambda x: x[1], reverse=True)
        return {item[0] for item in scored_ids[:5]}

    def _get_node_consensus_metrics(self, node_id: str) -> float:
        """Calculates a normalized reliability score based on edge citations."""
        try:
            # We check how many 'consensus' edges connect to this node
            all_edges = self.graph_store.get_all_edges()
            node_edges = [e for e in all_edges if e["source"] == node_id or e["target"] == node_id]
            
            if not node_edges: return 0.0
            
            total_citations = sum(e.get("citation_count", 1) for e in node_edges)
            # Logarithmic scaling to prevent 'super-nodes' from being 100x stronger than others
            return min(1.0, math.log1p(total_citations) / 5.0)
        except Exception:
            return 0.0

    def _format_consensus_context(self, nodes: List[Dict[str, Any]], edges: List[Dict[str, Any]]) -> str:
        """Serializes graph using natural language templates to reduce token bloat and hallucination."""
        lines = ["--- OBSERVED ENTITIES ---"]
        node_map = {}
        for n in nodes:
            n_id = n.get("id")
            name = n.get("name", n_id)
            node_map[n_id] = name
            lines.append(f"• {name}: {n.get('description', 'Technical concept.')[:200]}")
            
        lines.append("\n--- VERIFIED CAUSAL RELATIONSHIPS ---")
        for e in edges:
            src_n = node_map.get(e["source"], e["source"])
            tgt_n = node_map.get(e["target"], e["target"])
            
            sources = json.loads(e.get("source_files", "[]"))
            count = len(sources)
            # Flatten to natural language to stop 'node_id' hallucinations
            status = "HIGH CONSENSUS" if count > 1 else "SINGLE SOURCE"
            
            lines.append(
                f"Fact: {src_n} {e['relation'].replace('_', ' ')} {tgt_n} "
                f"(Support: {count} docs, {status})"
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