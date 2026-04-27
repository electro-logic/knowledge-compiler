"""
Strict Physics-Aware Ontology Validator for Knowledge Compiler.
v5.0: Implemented hierarchical layer constraints and semantic causality enforcement.
"""
import logging
from typing import List, Dict, Any, Optional, Set
from ir.schema import KnowledgeLayer

class OntologyValidator:
    def __init__(self) -> None:
        self.logger = logging.getLogger("OntologyValidator")
        
        # Layer ranking: Lower index is more fundamental (Physics is root)
        self.layer_rank: Dict[KnowledgeLayer, int] = {
            KnowledgeLayer.PHYSICS: 0,
            KnowledgeLayer.TIMING: 1,
            KnowledgeLayer.ARCHITECTURE: 2,
            KnowledgeLayer.LOGIC_RTL: 3,
            KnowledgeLayer.TOOLING: 4
        }

        # THE ONTOLOGY MATRIX: Fundamental type-to-type verb permissions
        self.allowed_matrix: Dict[tuple[str, str], set[str]] = {
            ("pattern", "failure"): {"fixes", "prevents", "mitigates"},
            ("pattern", "concept"): {"implements", "used_in", "depends_on", "enables"},
            ("pattern", "pattern"): {"depends_on", "implements", "similar_to", "contradicts"},
            ("failure", "failure"): {"causes", "increases", "similar_to", "correlates_with"},
            ("failure", "concept"): {"violates", "causes", "correlates_with"},
            ("failure", "pattern"): set(), 
            ("concept", "concept"): {"depends_on", "part_of", "similar_to", "causes", "used_in", "implements", "contradicts", "enables"},
            ("concept", "failure"): {"causes", "prevents", "violates"},
            ("concept", "pattern"): {"used_in"}
        }

        # HARD BAN LIST: Explicitly forbidden causal hallucinations identified by reviewers
        self.banned_causality: Set[tuple[str, str]] = {
            ("concept_metastability", "concept_unintended_latch_inference"),
            ("concept_distributed_ram", "concept_metastability"),
            ("concept_block_ram", "concept_metastability")
        }

    def validate_edges(
        self, 
        edges: List[Dict[str, Any]], 
        concepts: List[Any], 
        patterns: Optional[List[Any]] = None, 
        failures: Optional[List[Any]] = None
    ) -> List[Dict[str, Any]]:        
        valid_edges = []
        
        # 1. Build an object-aware node registry for layer and type lookup
        node_registry: Dict[str, Any] = {c.id: c for c in concepts}
        if patterns: node_registry.update({p.id: p for p in patterns})
        if failures: node_registry.update({f.id: f for f in failures})

        for edge in edges:
            src_id = edge.get("source", "")
            tgt_id = edge.get("target", "")
            rel = edge.get("relation", "").lower()
            
            if src_id == tgt_id or (src_id, tgt_id) in self.banned_causality:
                continue

            src_node = node_registry.get(src_id)
            tgt_node = node_registry.get(tgt_id)
            
            if not src_node or not tgt_node:
                self.logger.debug(f"Rejected orphaned edge: [{src_id}] -> [{tgt_id}]")
                continue

            # 2. Extract Type and Layer metadata
            src_type = getattr(src_node, 'type', 'pattern' if hasattr(src_node, 'problem') else 'unknown')
            tgt_type = getattr(tgt_node, 'type', 'pattern' if hasattr(tgt_node, 'problem') else 'unknown')
            
            src_layer = getattr(src_node, 'layer', KnowledgeLayer.PHYSICS)
            tgt_layer = getattr(tgt_node, 'layer', KnowledgeLayer.PHYSICS)

            # 3. Enforce Hierarchical Causality Rules
            if rel == "causes":
                # CAUSAL LAW: A higher-level abstraction cannot cause a more fundamental physical layer
                # e.g., RTL logic cannot "cause" the physics of SEUs (though it can be the victim)
                if self.layer_rank[src_layer] > self.layer_rank[tgt_layer]:
                    self.logger.debug(f"Causality Violation: {src_layer} cannot cause {tgt_layer}. Dropped.")
                    continue
            
            # 4. Enforce Type-Verb Constraints
            allowed_verbs = self.allowed_matrix.get((src_type, tgt_type), set())
            
            if rel in allowed_verbs:
                valid_edges.append(edge)
            else:
                # Attempt structural repair for common LLM inversion errors
                if self._try_auto_correct(edge, src_type, tgt_type, rel, valid_edges):
                    continue
                
                self.logger.debug(f"Ontology Violation: [{src_type}] --{rel}--> [{tgt_type}] is invalid.")
                
        return valid_edges

    def _try_auto_correct(
        self, 
        edge: Dict[str, Any], 
        src_type: str, 
        tgt_type: str, 
        rel: str, 
        valid_edges: List[Dict[str, Any]]
    ) -> bool:
        """Repairs common linguistic inversions (e.g. Failure 'fixes' Pattern)."""
        if src_type == "failure" and tgt_type == "pattern" and rel in {"fixes", "prevents", "mitigates"}:
            edge["source"], edge["target"] = edge["target"], edge["source"]
            valid_edges.append(edge)
            return True
            
        return False