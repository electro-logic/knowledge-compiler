"""
Strict Ontology Validator for the Knowledge Compiler.
Enforces the "Physics" of the Knowledge Graph by rejecting logically impossible edges.
"""
import logging
from typing import List, Dict, Any

class OntologyValidator:
    def __init__(self):
        self.logger = logging.getLogger("OntologyValidator")
        
        # THE ONTOLOGY MATRIX
        # Defines exactly which verbs are physically possible between node types.
        self.allowed_matrix = {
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

    def _get_node_type(self, node_id: str) -> str:
        """Infers the architectural type of a node based on its ID prefix."""
        if str(node_id).startswith("pattern_"): return "pattern"
        if str(node_id).startswith("fail_"): return "failure"
        if str(node_id).startswith("concept_"): return "concept"
        return "unknown"

    def validate_edges(self, edges: List[Dict[str, Any]], concepts: List[Any]) -> List[Dict[str, Any]]:        
        valid_edges = []

        # Create a fast O(1) lookup dictionary for concept sub-types
        concept_physics_map = {
            c.id: c.sub_type for c in concepts if hasattr(c, 'id') and hasattr(c, 'sub_type')
        }

        for edge in edges:
            source_id = edge.get("source", "")
            target_id = edge.get("target", "")
            relation = edge.get("relation", "").lower()
            
            # 1. Reject Self-Loops
            if source_id == target_id:
                continue

            source_type = self._get_node_type(source_id)
            target_type = self._get_node_type(target_id)
            
            # If the extraction mangled the ID and we can't type it, play it safe and reject
            if source_type == "unknown" or target_type == "unknown":
                print(f"  [ONTOLOGY] Rejected untyped edge: [{source_id}] --{relation}--> [{target_id}]")
                continue

            # --- THE FUNDAMENTAL LAW OF CAUSALITY ---
            if source_type == "concept" and relation == "causes":
                sub_type = concept_physics_map.get(source_id, "principle")
                if sub_type in ["property", "principle"]:
                    print(f"  [ONTOLOGY] Physics Violation: A {sub_type} [{source_id}] cannot cause [{target_id}]. Dropped.")
                    continue
            # ----------------------------------------
            
            # 2. Check the Matrix
            allowed_verbs = self.allowed_matrix.get((source_type, target_type), set())
            
            if relation in allowed_verbs:
                valid_edges.append(edge)
            else:
                # 3. Attempt Auto-Correction for inverted logic
                if self._try_auto_correct(edge, source_type, target_type, relation, valid_edges):
                    continue
                
                # If it can't be corrected, it is architectural nonsense. Drop it.
                print(f"  [ONTOLOGY] Dropped invalid physics: [{source_id}] --{relation}--> [{target_id}]")
                
        return valid_edges

    def _try_auto_correct(self, edge: Dict[str, Any], source_type: str, target_type: str, relation: str, valid_edges: List[Dict[str, Any]]) -> bool:
        """
        Attempts to gracefully fix common LLM inverted logic mistakes.
        Returns True if corrected and appended, False if unfixable.
        """
        # Common LLM mistake: Failure -> Pattern (fixes)
        # e.g., [fail_metastability] --fixes--> [pattern_synchronizer]
        if source_type == "failure" and target_type == "pattern" and relation in {"fixes", "prevents"}:
            print(f"  [ONTOLOGY] Auto-corrected inverted logic: [{source_id}] -> [{target_id}]")
            # Flip it!
            edge["source"], edge["target"] = edge["target"], edge["source"]
            valid_edges.append(edge)
            return True
            
        return False