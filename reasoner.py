"""
Grounded Authority Reasoning Engine for Knowledge Compiler v6.6.
v6.6: Added Layer-Ranked BFS, Functional Role Filtering, and Evidence Matrix Generation.
"""
import json
import logging
import math
from typing import Dict, Any, List, Set, Tuple

class ReasoningEngine:
    def __init__(self, llm_client: Any, compiler: Any, prompt_manager: Any, schema_path: str = "./domain_schema.json", analysis_llm_client: Any = None) -> None:
        self.llm_client = llm_client
        self.analysis_llm = analysis_llm_client or llm_client
        self.compiler = compiler
        self.prompts = prompt_manager
        self.graph_store = compiler.graph_store
        self.vector_store = compiler.vector_store
        self.logger = logging.getLogger("ReasoningEngine")
        
        # Load the Domain Schema Laws
        try:
            with open(schema_path, "r") as f:
                self.schema = json.load(f)
            self.layers = self.schema.get("hierarchy", {}).get("layers", {})
            self.structured_laws = self.schema.get("structured_laws", [])
        except Exception as e:
            self.logger.warning(f"Could not load schema strictly: {e}. Defaulting to flat hierarchy.")
            self.layers = {}
            self.structured_laws = []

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
            query,
            entry_node_ids=entry_node_ids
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
            response = self.analysis_llm.generate(prompt, json_mode=True)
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

        # Load all edges once for the whole scoring pass instead of once per candidate
        cached_edges = self.graph_store.get_all_edges()

        scored_ids = []
        seen = set()

        for cand in candidates:
            node_id = cand["id"]
            if node_id in seen: continue
            seen.add(node_id)

            # Consensus Logarithmic Weighting
            stats = self._get_node_consensus_metrics(node_id, cached_edges=cached_edges)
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
        return {item[0] for item in scored_ids[:10]}

    def _enforce_ontology_laws(self, nodes: List[Dict], edges: List[Dict], intent: str, query: str, entry_node_ids: Set[str] = None) -> Tuple[List[Dict], List[Dict]]:
        """Prunes edges that violate Domain Schema laws. Always passes 'contradicts' edges through."""
        valid_nodes = {}
        for n in nodes:
            layer = n.get("layer", "rtl")
            n["_rank"] = self.layers.get(layer, {}).get("rank", 3)
            valid_nodes[n["id"]] = n

        # Pre-build the set of nodes involved in any 'contradicts' edge.
        # Used by the FPGA-supremacy structured law.
        contradicted_node_ids: Set[str] = set()
        for e in edges:
            if e.get("relation") == "contradicts":
                contradicted_node_ids.add(e["source"])
                contradicted_node_ids.add(e["target"])

        query_lower = query.lower()
        radiation_context = "radiation" in query_lower

        valid_edges = []
        for e in edges:
            src = valid_nodes.get(e["source"])
            tgt = valid_nodes.get(e["target"])
            if not src or not tgt:
                continue

            relation = e.get("relation", "")

            # 'contradicts' edges are never pruned — they carry arbitration signal.
            if relation == "contradicts":
                valid_edges.append(e)
                continue

            # HARDCODED LAW 1: Root Cause Hierarchy (Physics First)
            # In a root-cause walk, only Physics (rank 0) or Timing (rank 1) can be causal sources.
            if intent == "root_cause" and relation == "causes" and src["_rank"] > 1:
                continue

            # HARDCODED LAW 2: Domain Affinity Gate (Aerospace)
            if radiation_context and src.get("domain") == "mechanical_logic":
                if float(e.get("weight", 0)) < 0.95:
                    continue

            # STRUCTURED LAWS from domain_schema.json
            prune = False
            for law in self.structured_laws:
                cond = law.get("condition", {})

                # Check source node type (e.g., failure nodes cannot fix things)
                if "source_node_type" in cond:
                    if (src.get("_node_type") in cond["source_node_type"] and
                            relation in cond.get("relation", [])):
                        prune = True
                        break

                # Check source + target functional role pair
                if "source_functional_role" in cond and "target_functional_role" in cond:
                    if (src.get("functional_role") in cond["source_functional_role"] and
                            tgt.get("functional_role") in cond["target_functional_role"] and
                            relation in cond.get("relation", [])):
                        prune = True
                        break

                # Check domain + context + contradiction presence (FPGA supremacy)
                if "source_domain" in cond and "context_contains" in cond:
                    context_keyword = cond["context_contains"]
                    if (context_keyword in query_lower and
                            src.get("domain") in cond.get("source_domain", []) and
                            relation in cond.get("relation", []) and
                            cond.get("source_has_contradiction") and
                            e["source"] in contradicted_node_ids):
                        prune = True
                        break

            if prune:
                continue

            valid_edges.append(e)

        # Retain only nodes that survived, but always keep entry nodes
        surviving_node_ids: Set[str] = set()
        for e in valid_edges:
            surviving_node_ids.add(e["source"])
            surviving_node_ids.add(e["target"])
        if entry_node_ids:
            surviving_node_ids.update(entry_node_ids)

        final_nodes = [n for n in valid_nodes.values() if n["id"] in surviving_node_ids]
        return final_nodes, valid_edges

    def _get_node_consensus_metrics(self, node_id: str, cached_edges: List[Dict] = None) -> float:
        try:
            all_edges = cached_edges if cached_edges is not None else self.graph_store.get_all_edges()
            node_edges = [e for e in all_edges if e["source"] == node_id or e["target"] == node_id]
            if not node_edges: return 0.0

            total_citations = sum(e.get("citation_count", 1) for e in node_edges)
            return min(1.0, math.log1p(total_citations) / 5.0)
        except Exception:
            return 0.0

    def _format_evidence_table(self, nodes: List[Dict], edges: List[Dict]) -> str:
        """Generates the Markdown Evidence Matrix with a dedicated conflict arbitration section."""
        node_map = {n["id"]: n.get("name", n["id"]) for n in nodes}

        sorted_edges = sorted(edges, key=lambda x: x.get("citation_count", 0), reverse=True)
        conflict_edges = [e for e in sorted_edges if e.get("relation") == "contradicts"]
        causal_edges = [e for e in sorted_edges if e.get("relation") != "contradicts"]

        lines = ["### KNOWLEDGE GRAPH EVIDENCE"]

        # --- Conflict section: shown first so the LLM sees it before causal evidence ---
        if conflict_edges:
            lines.append("\n### ⚠️ DOMAIN CONFLICTS DETECTED — Arbitration Required")
            lines.append("| Concept [Domain] | vs. | Alternative [Domain] | Context | Weight |")
            lines.append("| :--- | :---: | :--- | :--- | :--- |")
            for e in conflict_edges:
                src_n = node_map.get(e["source"], e["source"])
                tgt_n = node_map.get(e["target"], e["target"])
                src_node = next((n for n in nodes if n["id"] == e["source"]), {})
                tgt_node = next((n for n in nodes if n["id"] == e["target"]), {})
                src_dom = src_node.get("domain", "universal")
                tgt_dom = tgt_node.get("domain", "universal")
                raw_data = e.get("data", "{}")
                edge_meta = json.loads(raw_data) if isinstance(raw_data, str) else raw_data
                scope = edge_meta.get("context_scope", "Universal")
                weight = f"{float(e.get('weight', 1.0)):.2f}"
                lines.append(f"| {src_n} [{src_dom}] | **CONTRADICTS** | {tgt_n} [{tgt_dom}] | {scope} | {weight} |")

        # --- Causal evidence section ---
        lines.append("\n### CAUSAL EVIDENCE")
        lines.append("| Source Node | Relation | Target Node | Consensus Weight | Citations | Context Scope |")
        lines.append("| :--- | :--- | :--- | :--- | :--- | :--- |")

        for e in causal_edges[:10]:
            src_n = node_map.get(e["source"], e["source"])
            tgt_n = node_map.get(e["target"], e["target"])
            rel = e["relation"].replace("_", " ")
            weight = f"{float(e.get('weight', 1.0)):.2f}"
            cites = e.get("citation_count", 1)
            raw_data = e.get("data", "{}")
            edge_meta = json.loads(raw_data) if isinstance(raw_data, str) else raw_data
            scope = edge_meta.get("context_scope", "Universal")
            lines.append(f"| {src_n} | {rel} | {tgt_n} | {weight} | {cites} | {scope} |")

        return "\n".join(lines)