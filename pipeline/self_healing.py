"""
Orchestrates the logical bridging of isolated nodes with domain-specific awareness.
v3.2: Implements Causal Seeded Healing, expanded engineering verbs, and strict JSON formatting.
"""

import json
import uuid
import logging
from textwrap import dedent
from typing import Any, List, Dict, Set
from ir.schema import RelationEdge, RelationType


class SelfHealingEngine:
    def __init__(self, llm_client: Any, compiler: Any, graph_store: Any) -> None:
        self.llm = llm_client
        self.compiler = compiler
        self.graph_store = graph_store
        self.logger = logging.getLogger(__name__)

    def heal(self) -> None:
        """Identifies isolated nodes and welds them using engineering first principles."""
        stats = self.graph_store.get_connectivity_stats()
        isolated_ids = stats.get("isolated_node_ids", [])
        
        if not isolated_ids:
            print("[INFO] Graph is fully unified. No healing required.")
            return

        print(f"\n[SELF-HEALING] Bridging {len(isolated_ids)} islands using v3.2 Causal Templates...")
        
        for node_id in isolated_ids:
            try:
                self._bridge_node(node_id)
            except Exception as error:
                self.logger.error(f"Failed to bridge {node_id}: {error}")

    def _bridge_node(self, node_id: str) -> None:
        """Finds anchors and uses seeded LLM logic to establish expert-level edges."""
        source_context = self.graph_store.get_concept_context(node_id)
        source_node = source_context.get("node")
        if not source_node:
            return

# 1. Broad semantic search for neighbors
        search_query = f"{source_node.get('name')} {source_node.get('description')}"
        candidates = self.compiler.vector_store.search(query=search_query, top_k=10)
        
        # V3.5 FIX: Enforce strict semantic threshold to prevent garbage anchors
        MIN_SCORE = 0.70
        anchors = [c for c in candidates if c["id"] != node_id and c.get("score", 0) >= MIN_SCORE]
        
        if not anchors:
            self.logger.info(f"No strong semantic anchors found for {node_id}. Leaving isolated.")
            return

        # 2. Seeded Inference
        proposed_links = self._infer_expert_relations(source_node, anchors)
        
        # Add this mapping dictionary inside the method
        verb_mapping = {
            "uses": "used_in", "contains": "part_of", 
            "belongs_to": "part_of", "leads_to": "causes", 
            "solves": "fixes"
        }
        valid_relations = {
            "causes", "depends_on", "used_in", "fixes", 
            "contradicts", "part_of", "similar_to", "implements",
            "prevents", "mitigates", "increases", "decreases", "trades_off"
        }
        
        for link in proposed_links:
            try:
                if not isinstance(link, dict):
                    continue
                    
                raw_rel = link.get("relation", "similar_to").lower().strip()
                # Translate invalid verbs
                rel_type: RelationType = verb_mapping.get(raw_rel, raw_rel)
                
                # Fallback to similar_to if the LLM completely hallucinates a word
                if rel_type not in valid_relations:
                    rel_type = "similar_to"
                    
                target_id: str = link.get("target_id")
                
                if not target_id:
                    continue
                
                # 3. Create Edge
                new_edge = RelationEdge(
                    id=uuid.uuid4().hex[:6],
                    source=node_id,
                    target=target_id,
                    relation=rel_type,
                    confidence=0.85,
                    evidence_ids=[]
                )
                self.graph_store.add_relation(new_edge)
                print(f"    [BRIDGE] {source_node.get('name')} --{rel_type}--> {target_id}")

                # 4. Persistence Sync
                self._sync_vector(node_id)
                self._sync_vector(target_id)
                
            except Exception as e:
                self.logger.warning(f"Bridge failed for {node_id}: {e}")

    def _sync_vector(self, node_id: str) -> None:
        """Ensures the vector store reflects the new graph connectivity."""
        context = self.graph_store.get_concept_context(node_id)
        node_data = context.get("node")
        if node_data:
            self.compiler.vector_store.upsert_node(node_id, node_data, "concept")

    def _infer_expert_relations(self, source: Dict[str, Any], candidates: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """LLM induction using domain-specific verbs and causal seeding."""
        candidate_str = "\n".join([
            f"- ID: {c['id']} | Name: {c['metadata'].get('name')} | Desc: {c['metadata'].get('description')}"
            for c in candidates
        ])

        # FIXED: Added a strict 'Example Output' block so the LLM outputs dicts instead of strings
        prompt = dedent(f"""
            Task: Establish logical hardware engineering relations for an isolated concept.
            
            Target Concept:
            - Name: {source.get('name')}
            - Description: {source.get('description')}
            
            Potential Anchor Neighbors:
            {candidate_str}
            
            Expert Causal Templates:
            - Violation (Setup/Hold/Reset) --causes--> Metastability
            - Synchronizer --prevents--> Metastability
            - Pipelining --increases--> Max Clock Frequency
            - Design Pattern --implements--> Hardware Mechanism
            
            Instructions:
            1. Use engineering first principles to infer relationships.
            2. Allowed RelationTypes: causes, depends_on, used_in, fixes, prevents, mitigates, increases, decreases, trades_off.
            3. Output ONLY a JSON list of objects containing "target_id" and "relation".
            
            Example Output:
            [
              {{"target_id": "concept_clock_skew", "relation": "causes"}},
              {{"target_id": "pattern_pipelining", "relation": "mitigates"}}
            ]
            
            Output:
        """)

        response = self.llm.generate(prompt, json_mode=True)
        try:
            clean_json = response.strip().strip("`").replace("json", "").strip()
            parsed_data = json.loads(clean_json)
            
            # Defensive extraction in case the LLM wraps the list in an object
            if isinstance(parsed_data, dict):
                for val in parsed_data.values():
                    if isinstance(val, list):
                        return val
                return [parsed_data]
            elif isinstance(parsed_data, list):
                return parsed_data
            return []
        except (json.JSONDecodeError, ValueError):
            return []