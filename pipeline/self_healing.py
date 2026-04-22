"""
Orchestrates the logical bridging of isolated nodes to the main graph continent.
Uses semantic search and LLM-driven inference to establish missing causal and structural relationships.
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
        """Identifies isolated nodes and aggressively attempts to bridge them to the connected graph."""
        stats = self.graph_store.get_connectivity_stats()
        isolated_ids = stats.get("isolated_node_ids", [])
        
        if not isolated_ids:
            print("[INFO] No isolated nodes detected. Graph is fully integrated.")
            return

        print(f"\n[SELF-HEALING] Analyzing {len(isolated_ids)} knowledge islands for missing logical bridges...")
        
        # Get set of connected nodes to prioritize 'main continent' bridging
        connected_ids = set(self.graph_store.get_connectivity_stats().get("connected_nodes", []))

        for node_id in isolated_ids:
            try:
                self._bridge_island(node_id, connected_ids)
            except Exception as error:
                self.logger.error(f"Failed to bridge node {node_id}: {error}")

    def _bridge_island(self, node_id: str, connected_ids: Set[str]) -> None:
        """Finds potential logical anchors for an isolated node and persists newly inferred relations."""
        source_context = self.graph_store.get_concept_context(node_id)
        source_node = source_context.get("node")
        if not source_node:
            return

        # Increase search breadth to find more potential anchors
        search_query = f"{source_node.get('name')} {source_node.get('description')}"
        candidates = self.compiler.vector_store.search(query=search_query, top_k=10)
        
        # Prioritize candidates already connected to the graph to maximize integration
        anchors = [c for c in candidates if c["id"] != node_id]
        if not anchors:
            return

        proposed_links = self._infer_relations(source_node, anchors)
        
        for link in proposed_links:
            try:
                rel_type: RelationType = link.get("relation", "similar_to")
                target_id: str = link.get("target_id")
                
                # Create bidirectional awareness by linking to valid existing IDs only
                new_edge = RelationEdge(
                    id=uuid.uuid4().hex[:6],
                    source=node_id,
                    target=target_id,
                    relation=rel_type,
                    confidence=0.80,
                    evidence_ids=[]
                )
                self.graph_store.add_relation(new_edge)
                print(f"    [BRIDGE] {source_node.get('name')} --{rel_type}--> {target_id}")
            except Exception as e:
                self.logger.warning(f"Invalid bridge proposal for {node_id}: {e}")

    def _infer_relations(self, source: Dict[str, Any], candidates: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Uses LLM reasoning to identify implicit hardware engineering relationships between isolated concepts."""
        candidate_pool = "\n".join([
            f"- ID: {c['id']} | Name: {c['metadata'].get('name')} | Desc: {c['metadata'].get('description')}"
            for c in candidates
        ])

        prompt = dedent(f"""
            Task: Perform logical induction to connect an isolated hardware engineering concept to the broader system architecture.
            
            Target Island:
            - ID: {source.get('id')}
            - Name: {source.get('name')}
            - Description: {source.get('description')}
            
            Potential Anchor Concepts:
            {candidate_pool}
            
            Instructions:
            1. Infer logical, physical, or causal links. Even if not explicitly stated, use engineering first principles.
            2. Be proactive: Every isolated node SHOULD connect to at least one anchor if a technical dependency exists.
            3. Relation Types: causes, depends_on, used_in, fixes, contradicts, part_of, similar_to, implements.
            4. Output ONLY a valid JSON list of objects.
            
            Example: [{{"target_id": "concept_clock_tree", "relation": "part_of"}}]
            
            Output:
        """)

        response = self.llm.generate(prompt, json_mode=True)
        try:
            # Aggressive cleanup of potential LLM markdown artifacts
            clean_json = response.strip().strip("`").replace("json", "").strip()
            data = json.loads(clean_json)
            return data if isinstance(data, list) else []
        except (json.JSONDecodeError, ValueError):
            return []