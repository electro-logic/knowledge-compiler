"""
Grounded Authority Reasoning Engine for Knowledge Compiler v6.6.
v6.6: Added Layer-Ranked BFS, Functional Role Filtering, and Evidence Matrix Generation.
"""
import json
import logging
import math
from typing import Dict, Any, List, Set, Tuple

class ReasoningEngine:
    def __init__(self, llm_client: Any, compiler: Any, prompt_manager: Any, schema_path: str = "./domain_schema.json") -> None:
        self.llm_client = llm_client
        self.compiler = compiler
        self.prompts = prompt_manager
        self.graph_store = compiler.graph_store
        self.vector_store = compiler.vector_store
        self.logger = logging.getLogger("ReasoningEngine")
        
        # Load the v6.6 Domain Schema Laws
        try:
            with open(schema_path, "r") as f:
                self.schema = json.load(f)
            self.layers = self.schema.get("hierarchy", {}).get("layers", {})
        except Exception as e:
            self.logger.warning(f"Could not load schema strictly: {e}. Defaulting to flat hierarchy.")
            self.layers = {}
        
        # Performance & Traversal Limits
        self.max_depth: int = 4
        self.weight_decay: float = 0.90
        self.top_k_candidates: int = 12

    def ask(self, query: str, lexicon: str = "", **kwargs) -> Dict[str, Any]:
        """Executes intent-aware, law-enforced graph traversal and synthesizes an evidence-backed response."""
        # 1. INTENT & ROLE TAGGING (The Scalpel)
        analysis = self._analyze_query(query)
        entities = analysis.get("entities", [])
        intent = analysis.get("intent", "explanation") # root_cause, fix, alternative, explanation
        target_role = analysis.get("functional_role", None)
        
        # 2. CONSENSUS-BOOSTED RETRIEVAL
        entry_node_ids = self._get_consensus_boosted_nodes(entities, query, target_role)
        if not entry_node_ids:
            return {"answer": "Insufficient verified knowledge for this query.", "nodes": [], "edges": []}

        # 3. GRAPH WALK
        direction = "backward" if intent == "root_cause" else ("forward" if intent in ["fix", "alternative"] else "both")
        subgraph = self.graph_store.get_decayed_subgraph(
            start_node_ids=list(entry_node_ids),
            max_depth=self.max_depth,
            decay_factor=self.weight_decay,
            direction=direction
        )
        
        # 4. LAW ENFORCEMENT (The Gatekeeper)
        nodes, edges = self._enforce_ontology_laws(
            subgraph.get("nodes", []), 
            subgraph.get("edges", []), 
            intent, 
            query
        )

        if not nodes:
            return {"answer": "Graph walk found data, but it violated strict ontology/physics laws and was pruned.", "nodes": list(entry_node_ids), "edges": []}

        # 5. SYNTHESIS & PROVENANCE MATRIX (The Audit)
        evidence_matrix = self._format_evidence_table(nodes, edges)
        synthesis_rules = self.prompts.get_synthesis_instructions()
        
        reasoning_prompt = (
            f"### KNOWLEDGE COMPILER EVIDENCE MATRIX\n"
            f"Use ONLY the following validated nodes and relationships to answer.\n\n"
            f"{evidence_matrix}\n\n"
            f"### USER QUERY\n{query}\n\n"
            f"### ARBITRATION & SYNTHESIS RULES\n{synthesis_rules}\n"
            f"CRITICAL: You MUST output a '### Provenance Trace' section at the end of your answer containing a Markdown table of the top nodes used."
        )

        answer = self.llm_client.generate(reasoning_prompt, json_mode=False)
        
        return {
            "answer": answer,
            "nodes": [n["id"] for n in nodes],
            "edges": [[e["source"], e["target"]] for e in edges],
            "mentions": list(entry_node_ids),
            "intent": intent
        }

    def _analyze_query(self, query: str) -> Dict[str, Any]:
        """Extracts intent, entities, and functional roles (e.g., 'power', 'reset')."""
        prompt = (
            f"Analyze this hardware query. Output JSON with:\n"
            f"- 'intent': (root_cause, fix, alternative, explanation)\n"
            f"- 'functional_role': (power, timing, reset, cdc, radiation_hardening, or null)\n"
            f"- 'entities': [list of key terms]\n"
            f"Query: {query}"
        )
        try:
            response = self.llm_client.generate(prompt, json_mode=True)
            return json.loads(response) if isinstance(response, str) else response
        except Exception:
            return {"entities": [], "intent": "explanation", "functional_role": None}

    def _get_consensus_boosted_nodes(self, entities: List[str], query: str, target_role: str = None) -> Set[str]:
        """Fetches candidates, applying functional role biases to prevent 'Reset' gravity for 'Power' queries."""
        candidates = []
        search_targets = entities if entities else [query]
        
        for target in search_targets:
            hits = self.vector_store.search(target, top_k=self.top_k_candidates)
            candidates.extend(hits)
            
        if not candidates: return set()

        scored_ids = []
        seen = set()
        
        for cand in candidates:
            node_id = cand["id"]
            if node_id in seen: continue
            seen.add(node_id)
            
            # Consensus Logarithmic Weighting
            stats = self._get_node_consensus_metrics(node_id)
            score = (cand.get("score", 0.5) * 0.4) + (stats * 0.6)
            
            # Functional Role Tagging Boost
            # If the query is about 'power' (Clock Gating), penalize nodes strictly tagged for 'reset'
            if target_role:
                if target_role in node_id.lower():
                    score *= 1.5  # Match boost
                elif "reset" in node_id.lower() and target_role == "power":
                    score *= 0.1  # Severe penalty for semantic cross-contamination
                    
            scored_ids.append((node_id, score))
            
        scored_ids.sort(key=lambda x: x[1], reverse=True)
        return {item[0] for item in scored_ids[:5]}

    def _enforce_ontology_laws(self, nodes: List[Dict], edges: List[Dict], intent: str, query: str) -> Tuple[List[Dict], List[Dict]]:
        """Prunes edges and nodes that violate the v6.6 Domain Schema laws."""
        valid_nodes = {}
        for n in nodes:
            # Assign integer rank based on schema
            layer = n.get("layer", "rtl")
            n["_rank"] = self.layers.get(layer, {}).get("rank", 3)
            valid_nodes[n["id"]] = n

        valid_edges = []
        radiation_context = "radiation" in query.lower()

        for e in edges:
            src = valid_nodes.get(e["source"])
            tgt = valid_nodes.get(e["target"])
            if not src or not tgt: continue

            # LAW 1: Root Cause Hierarchy (Physics First)
            # If finding a root cause, an architecture (rank 2) CANNOT cause physics (rank 0).
            if intent == "root_cause" and e["relation"] == "causes":
                if src["_rank"] > 1:  # Only Physics (0) or Timing (1) can be a root cause
                    continue
            
            # LAW 2: Domain Affinity Gates
            # Prune mechanical logic from aerospace queries unless confidence is extremely high
            src_domain = src.get("domain", "")
            if radiation_context and src_domain == "mechanical_logic":
                if float(e.get("weight", 0)) < 0.95:
                    continue

            valid_edges.append(e)

        # Retain only nodes that survived edge pruning
        surviving_node_ids = set()
        for e in valid_edges:
            surviving_node_ids.add(e["source"])
            surviving_node_ids.add(e["target"])
            
        final_nodes = [n for n in valid_nodes.values() if n["id"] in surviving_node_ids]
        return final_nodes, valid_edges

    def _get_node_consensus_metrics(self, node_id: str) -> float:
        try:
            all_edges = self.graph_store.get_all_edges()
            node_edges = [e for e in all_edges if e["source"] == node_id or e["target"] == node_id]
            if not node_edges: return 0.0
            
            total_citations = sum(e.get("citation_count", 1) for e in node_edges)
            return min(1.0, math.log1p(total_citations) / 5.0)
        except Exception:
            return 0.0

    def _format_evidence_table(self, nodes: List[Dict], edges: List[Dict]) -> str:
        """Generates the Markdown Evidence Matrix for White-Box Traceability."""
        lines = ["### KNOWLEDGE GRAPH EVIDENCE"]
        lines.append("| Source Node | Relation | Target Node | Consensus Weight | Citations | Context Scope |")
        lines.append("| :--- | :--- | :--- | :--- | :--- | :--- |")
        
        node_map = {n["id"]: n.get("name", n["id"]) for n in nodes}
        
        # Sort edges by citation count (highest consensus first)
        edges = sorted(edges, key=lambda x: x.get("citation_count", 0), reverse=True)
        
        # Hard cap to top 10 most relevant edges to reduce LLM latency and context bloat
        for e in edges[:10]:
            src_n = node_map.get(e["source"], e["source"])
            tgt_n = node_map.get(e["target"], e["target"])
            rel = e["relation"].replace('_', ' ')
            weight = f"{float(e.get('weight', 1.0)):.2f}"
            cites = e.get("citation_count", 1)
            
            # FIXED: Safely parse JSON string from SQLite 'data' column 
            raw_data = e.get("data", "{}")
            edge_meta = json.loads(raw_data) if isinstance(raw_data, str) else raw_data
            scope = edge_meta.get("context_scope", "Universal")
            
            lines.append(f"| {src_n} | {rel} | {tgt_n} | {weight} | {cites} | {scope} |")
            
        return "\n".join(lines)