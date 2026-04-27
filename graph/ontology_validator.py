"""
Strict Ontology Validator for the Knowledge Compiler.
v4.8: Upgraded to use type-safe object mapping for node classification.
"""
import logging
from typing import List, Dict, Any, Optional

class OntologyValidator:
    def __init__(self) -> None:
        self.logger = logging.getLogger("OntologyValidator")
        
        # THE ONTOLOGY MATRIX
        # Defines exactly which verbs are physically possible between node types.
        self.allowed_matrix: Dict[tuple[str, str], set[str]] = {
            ("pattern", "failure"): {"fixes", "prevents", "mitigates"},
            ("pattern", "concept"): {"implements", "used_in", "depends_on"},
            ("pattern", "pattern"): {"depends_on", "implements", "similar_to"},
            ("failure", "failure"): {"causes", "increases", "similar_to"},
            ("failure", "concept"): {"affects", "causes", "violates"},
            ("failure", "pattern"): set(), 
            ("concept", "concept"): {"depends_on", "part_of", "similar_to", "relates_to", "causes", "used_in", "implements", "contradicts"},
            ("concept", "failure"): {"causes", "prevents"},
            ("concept", "pattern"): {"used_in"}
        }

    def _get_node_type(self, node_id: str, type_map: Dict[str, str]) -> str:
        if node_id in type_map: 
            return type_map[node_id]
        if str(node_id).startswith("pattern_"): return "pattern"
        if str(node_id).startswith("fail_"): return "failure"
        if str(node_id).startswith("concept_"): return "concept"
        return "unknown"

    def validate_edges(
        self, 
        edges: List[Dict[str, Any]], 
        concepts: List[Any], 
        patterns: Optional[List[Any]] = None, 
        failures: Optional[List[Any]] = None
    ) -> List[Dict[str, Any]]:        
        valid_edges = []

        type_map = {c.id: "concept" for c in concepts} if concepts else {}
        if patterns: 
            type_map.update({p.id: "pattern" for p in patterns})
        if failures: 
            type_map.update({f.id: "failure" for f in failures})

        concept_physics_map = {
            c.id: getattr(c, 'sub_type', "principle") for c in (concepts or [])
        }

        for edge in edges:
            source_id = edge.get("source", "")
            target_id = edge.get("target", "")
            relation = edge.get("relation", "").lower()
            
            if source_id == target_id:
                continue

            source_type = self._get_node_type(source_id, type_map)
            target_type = self._get_node_type(target_id, type_map)
            
            if source_type == "unknown" or target_type == "unknown":
                self.logger.debug(f"Rejected untyped edge: [{source_id}] --{relation}--> [{target_id}]")
                continue

            if source_type == "concept" and relation == "causes":
                sub_type = concept_physics_map.get(source_id, "principle")
                if sub_type in ["property", "principle"]:
                    self.logger.debug(f"Physics Violation: A {sub_type} [{source_id}] cannot cause [{target_id}]. Dropped.")
                    continue
            
            allowed_verbs = self.allowed_matrix.get((source_type, target_type), set())
            
            if relation in allowed_verbs:
                valid_edges.append(edge)
            else:
                if self._try_auto_correct(edge, source_type, target_type, relation, valid_edges):
                    continue
                
                self.logger.debug(f"Dropped invalid physics: [{source_id}] --{relation}--> [{target_id}]")
                
        return valid_edges

    def _try_auto_correct(
        self, 
        edge: Dict[str, Any], 
        source_type: str, 
        target_type: str, 
        relation: str, 
        valid_edges: List[Dict[str, Any]]
    ) -> bool:
        if source_type == "failure" and target_type == "pattern" and relation in {"fixes", "prevents"}:
            self.logger.debug(f"Auto-corrected inverted logic: [{edge['source']}] -> [{edge['target']}]")
            edge["source"], edge["target"] = edge["target"], edge["source"]
            valid_edges.append(edge)
            return True
            
        return False