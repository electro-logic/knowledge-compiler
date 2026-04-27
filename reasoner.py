"""
Reasoning Engine for Knowledge Compiler.
v5.3: Resolved Format Paradox by disabling JSON mode for synthesis; aligned causal weight decay.
"""

import json
import logging
from typing import Dict, Any, List, Set

class ReasoningEngine:
    def __init__(self, llm_client: Any, compiler: Any) -> None:
        self.llm_client = llm_client
        self.compiler = compiler
        self.graph_store = compiler.graph_store
        self.vector_store = compiler.vector_store
        self.logger = logging.getLogger("ReasoningEngine")
        self.max_depth: int = 3
        self.weight_decay: float = 0.85 # v5.3: Synchronized with directional BFS decay

    def _analyze_query(self, query: str) -> Dict[str, Any]:
        """Extracts precision entities and determines traversal intent (backward/forward/both)."""
        prompt = (
            "You are a hardware engineering query analyzer. Identify:\n"
            "1. Core technical components/principles (entities).\n"
            "2. Traversal intent: 'backward' (asking for causes/origins), 'forward' (asking for effects/fixes), "
            "or 'both' (general explanation).\n\n"
            "Output ONLY valid JSON. Example: {\"entities\": [\"metastability\"], \"intent\": \"backward\"}\n\n"
            f"Query: {query}"
        )
        try:
            # Explicitly request JSON mode for the structural analysis pass [cite: 141-142]
            response_text = self.llm_client.generate(prompt, json_mode=True).strip()
            
            # Sanitize potential markdown code blocks from extraction [cite: 142]
            if response_text.startswith("```json"):
                response_text = response_text[7:-3].strip()
            elif response_text.startswith("```"):
                response_text = response_text[3:-3].strip()
                
            data = json.loads(response_text)
            self.logger.info(f"[REASONER] Query Metadata: {data}")
            return data
        except Exception as error:
            self.logger.warning(f"[REASONER] Analysis failed ({error}), falling back to default traversal.")
            return {"entities": [query], "intent": "both"}

    def ask(self, query: str, lexicon: str = "", strict_mode: bool = True) -> Dict[str, Any]:
        """Executes a multi-hop intent-aware graph walk to synthesize an engineering answer."""
        self.logger.info(f"[REASONER] Executing query: {query}")
        
        # 1. Intent Analysis: Anchor the search and determine walk direction [cite: 143-144]
        analysis = self._analyze_query(query)
        entities = analysis.get("entities", [query])
        intent = analysis.get("intent", "both")
        
        # 2. Precision Entry point lookup via Vector search [cite: 80, 144]
        entry_node_ids: Set[str] = set()
        for entity in entities:
            hits = self.vector_store.search(entity, top_k=2, apply_boosting=True)
            for hit in hits:
                entry_node_ids.add(hit["id"])
        
        if not entry_node_ids:
            return {
                "answer": "Insufficient knowledge base coverage to answer this query.",
                "nodes": [], "edges": [], "mentions": []
            }

        # 3. Intent-Aware Directional BFS over the SQLite graph [cite: 79, 145-146, 257-258]
        subgraph = self.graph_store.get_decayed_subgraph(
            start_node_ids=list(entry_node_ids),
            max_depth=self.max_depth,
            decay_factor=self.weight_decay,
            direction=intent
        )
        
        nodes = subgraph.get("nodes", [])
        edges = subgraph.get("edges", [])
        
        if not nodes:
            return {
                "answer": "No causal pathways found connecting to the requested concepts.",
                "nodes": list(entry_node_ids), "edges": [], "mentions": list(entry_node_ids)
            }

        # 4. Context Serialization [cite: 154-157]
        context_block = self._format_context(nodes, edges)
        
        reasoning_prompt = (
            "You are an expert hardware engineering assistant. Answer the user's query using ONLY "
            "the provided knowledge graph context. The context contains nodes and weighted causal edges.\n\n"
            f"User Query: {query}\n\n"
            f"Knowledge Graph Context:\n{context_block}\n\n"
            "Instructions:\n"
            "1. Base your answer strictly on the provided context.\n"
            "2. Explicitly cite the consensus chains (source -> relation -> target) used to form your answer.\n"
            "3. Acknowledge and resolve any contradictions based on the edge context scopes.\n"
            "4. If the graph lacks sufficient data, state that explicitly."
        )

        # v5.3 FIX: Explicitly disable JSON mode to allow natural language engineering explanations
        answer = self.llm_client.generate(reasoning_prompt, json_mode=False)
        
        return {
            "answer": answer,
            "nodes": [n["id"] for n in nodes],
            "edges": [[e["source"], e["target"]] for e in edges],
            "mentions": list(entry_node_ids),
            "intent": intent
        }

    def _format_context(self, nodes: List[Dict[str, Any]], edges: List[Dict[str, Any]]) -> str:
        """Serializes the multi-hop neighborhood into a structured text block for LLM reasoning."""
        context_lines = ["--- ENTITIES ---"]
        node_map = {}
        for node in nodes:
            n_id = node.get("id", "")
            name = node.get("name", n_id)
            # v5.3: Multi-attribute description capture [cite: 155]
            desc = node.get("description") or node.get("problem") or node.get("symptom", "No metadata available.")
            node_map[n_id] = name
            context_lines.append(f"[{n_id}] {name}: {desc}")
            
        context_lines.append("\n--- CAUSAL PATHWAYS ---")
        for edge in edges:
            src_id = edge.get("source")
            tgt_id = edge.get("target")
            src_name = node_map.get(src_id, src_id)
            tgt_name = node_map.get(tgt_id, tgt_id)
            rel = edge.get("relation", "related_to")
            wt = edge.get("decayed_weight", edge.get("weight", 1.0))
            ctx = edge.get("metadata", {}).get("context_scope", "Universal")
            context_lines.append(
                f"({src_name}) --[{rel}]--> ({tgt_name}) | Confidence Weight: {wt:.2f} | Context Scope: {ctx}"
            )
            
        return "\n".join(context_lines)