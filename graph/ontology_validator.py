"""
Modular Domain-Agnostic Ontology Validator for Knowledge Compiler.
v5.4: Removed KnowledgeLayer Enum dependency to resolve ImportError.
"""
import json
import logging
from typing import List, Dict, Any, Optional, Set

class OntologyValidator:
    def __init__(self, schema_path: str = "./domain_schema.json") -> None:
        self.logger = logging.getLogger("OntologyValidator")
        
        # Dynamic containers for schema-defined rules
        self.layer_rank: Dict[str, int] = {} # v5.4: Uses strings for modularity
        self.allowed_matrix: Dict[tuple[str, str], set[str]] = {}
        self.auto_corrections: List[Dict[str, Any]] = []
        self.negative_constraints: List[Dict[str, Any]] = []
        
        self._load_schema(schema_path)

    def _load_schema(self, path: str) -> None:
        """Hydrates the validator rules from an external JSON configuration."""
        try:
            with open(path, 'r', encoding='utf-8') as f:
                config = json.load(f)
            
            # 1. Map hierarchical layers to numerical ranks (v5.4: key is str)
            for name, rank in config.get("layers", {}).items():
                self.layer_rank[name.lower()] = rank

            # 2. Build the Permission Matrix (Type-Verb constraints)
            for rule in config.get("allowed_matrix", []):
                key = (rule["source_type"], rule["target_type"])
                self.allowed_matrix[key] = set(rule["verbs"])

            # 3. Load logic for structural repairs and negative constraints
            self.auto_corrections = config.get("auto_corrections", [])
            self.negative_constraints = config.get("negative_constraints", [])
            
            self.logger.info(f"Successfully loaded domain schema: {config.get('domain_name', 'Unknown')}")
        except Exception as e:
            self.logger.error(f"Failed to load modular ontology schema: {e}. Validator is in PASS-THROUGH mode.")

    def validate_edges(
        self, 
        edges: List[Dict[str, Any]], 
        concepts: List[Any], 
        patterns: Optional[List[Any]] = None, 
        failures: Optional[List[Any]] = None
    ) -> List[Dict[str, Any]]:        
        valid_edges = []
        
        # Build node registry for fast metadata lookup
        node_registry: Dict[str, Any] = {c.id: c for c in concepts}
        if patterns: node_registry.update({p.id: p for p in patterns})
        if failures: node_registry.update({f.id: f for f in failures})

        for edge in edges:
            src_id = edge.get("source", "")
            tgt_id = edge.get("target", "")
            rel = edge.get("relation", "").lower()
            
            src_node = node_registry.get(src_id)
            tgt_node = node_registry.get(tgt_id)
            
            if src_id == tgt_id or not src_node or not tgt_node:
                continue

            # Extract metadata [cite: 234-235]
            src_type = getattr(src_node, 'type', 'concept')
            tgt_type = getattr(tgt_node, 'type', 'concept')
            # v5.4: Default to 'physics' string if layer missing
            src_layer = str(getattr(src_node, 'layer', 'physics')).lower()
            tgt_layer = str(getattr(tgt_node, 'layer', 'physics')).lower()

            # 1. Enforce Hierarchical Rank Constraints (Physics Laws)
            if rel == "causes" and self.layer_rank:
                s_rank = self.layer_rank.get(src_layer, 0)
                t_rank = self.layer_rank.get(tgt_layer, 0)
                if s_rank > t_rank:
                    self.logger.debug(f"Causality Violation: {src_layer} (Rank {s_rank}) cannot cause {tgt_layer} (Rank {t_rank}).")
                    continue
            
            # 2. Enforce Attribute-Based Negative Constraints
            if self._is_negatively_constrained(src_node, tgt_node, rel):
                continue

            # 3. Enforce Type-Verb Allowed Matrix
            allowed_verbs = self.allowed_matrix.get((src_type, tgt_type), set())
            if rel in allowed_verbs:
                valid_edges.append(edge)
            else:
                # 4. Attempt Schema-Defined Auto-Correction
                if self._try_schema_correction(edge, src_type, tgt_type, rel, valid_edges):
                    continue
                self.logger.debug(f"Ontology Violation: [{src_type}] --{rel}--> [{tgt_type}] is forbidden.")
                
        return valid_edges

    def _is_negatively_constrained(self, src: Any, tgt: Any, rel: str) -> bool:
        """Checks if a relation violates fine-grained sub-type or ID constraints."""
        s_sub = getattr(src, 'sub_type', None)
        t_sub = getattr(tgt, 'sub_type', None)
        
        for constraint in self.negative_constraints:
            s_match = not constraint.get("source_sub_type") or constraint["source_sub_type"] == s_sub
            t_match = not constraint.get("target_sub_type") or constraint["target_sub_type"] == t_sub
            r_match = constraint.get("relation") == rel
            
            if s_match and t_match and r_match:
                self.logger.debug(f"Edge rejected: {constraint.get('description')}")
                return True
        return False

    def _try_schema_correction(self, edge: Dict[str, Any], src_t: str, tgt_t: str, rel: str, valid_list: list) -> bool:
        """Executes flipping or mapping actions defined in the domain schema."""
        for corr in self.auto_corrections:
            if src_t == corr["source_type"] and tgt_t == corr["target_type"] and rel in corr["verbs"]:
                if corr["action"] == "flip":
                    edge["source"], edge["target"] = edge["target"], edge["source"]
                    valid_list.append(edge)
                    return True
        return False