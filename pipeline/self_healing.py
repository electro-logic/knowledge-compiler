"""
Orchestrates the logical bridging of isolated nodes and synchronizes the vector store.
Uses LLM-driven inference to establish missing edges and re-indexes nodes to maintain semantic alignment.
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
        """Identifies isolated nodes and bridges them while ensuring vector store persistence."""
        stats = self.graph_store.get_connectivity_stats()
        isolated_ids = stats.get("isolated_node_ids", [])
        
        if not isolated_ids:
            print("[INFO] No isolated nodes detected. Graph continent is fully unified.")
            return

        print(f"\n[SELF-HEALING] Analyzing {len(isolated_ids)} knowledge islands for logical integration...")
        
        for node_id in isolated_ids:
            try:
                self._process_island_bridging(node_id)
            except Exception as error:
                self.logger.error(f"Failed to bridge node {node_id}: {error}")

    def _process_island_bridging(self, node_id: str) -> None:
        """Finds logical anchors, creates edges, and triggers vector store re-indexing."""
        source_context = self.graph_store.get_concept_context(node_id)
        source_node_data = source_context.get("node")
        if not source_node_data:
            return

        # 1. Semantic search for potential anchors
        search_query = f"{source_node_data.get('name')} {source_node_data.get('description')}"
        candidates = self.compiler.vector_store.search(query=search_query, top_k=10)
        
        anchors = [c for c in candidates if c["id"] != node_id]
        if not anchors:
            return

        # 2. LLM Inference for logical edges
        proposed_links = self._infer_relations(source_node_data, anchors)
        
        if not proposed_links:
            return

        for link in proposed_links:
            try:
                rel_type: RelationType = link.get("relation", "similar_to")
                target_id: str = link.get("target_id")
                
                # 3. Persist to Graph Store (SQLite)
                new_edge = RelationEdge(
                    id=uuid.uuid4().hex[:6],
                    source=node_id,
                    target=target_id,
                    relation=rel_type,
                    confidence=0.80,
                    evidence_ids=[]
                )
                self.graph_store.add_relation(new_edge)
                print(f"    [BRIDGE] {source_node_data.get('name')} --{rel_type}--> {target_id}")

                # 4. Persistence Sync: Re-upsert both nodes in Vector Store to reflect new context
                self._refresh_vector_metadata(node_id)
                self._refresh_vector_metadata(target_id)
                
            except Exception as e:
                self.logger.warning(f"Failed to persist bridge for {node_id}: {e}")

    def _refresh_vector_metadata(self, node_id: str) -> None:
        """Updates the vector store record for a node to include its newly formed relationships."""
        context = self.graph_store.get_concept_context(node_id)
        node_data = context.get("node")
        if node_data:
            # We use the existing compiler logic to ensure the vector store metadata 
            # now reflects the 'connected' state of the node.
            self.compiler.vector_store.upsert_node(node_id, node_data, "concept")

    def _infer_relations(self, source: Dict[str, Any], candidates: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Invokes LLM logic to determine engineering-grade connections between disparate concepts."""
        candidate_pool = "\n".join([
            f"- ID: {c['id']} | Name: {c['metadata'].get('name')} | Desc: {c['metadata'].get('description')}"
            for c in candidates
        ])

        prompt = dedent(f"""
            Task: Establish logical hardware engineering relationships for an isolated concept.
            
            Target Island:
            - ID: {source.get('id')}
            - Name: {source.get('name')}
            - Description: {source.get('description')}
            
            Potential Anchor Concepts:
            {candidate_pool}
            
            Instructions:
            1. Identify physical, causal, or architectural links using hardware first principles.
            2. Valid Relations: causes, depends_on, used_in, fixes, contradicts, part_of, similar_to, implements.
            3. Output ONLY a valid JSON list of objects.
            
            Example: [{{"target_id": "concept_clock_tree", "relation": "part_of"}}]
            
            Output:
        """)

        response = self.llm.generate(prompt, json_mode=True)
        try:
            clean_json = response.strip().strip("`").replace("json", "").strip()
            data = json.loads(clean_json)
            return data if isinstance(data, list) else []
        except (json.JSONDecodeError, ValueError):
            return []