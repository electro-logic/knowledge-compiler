"""
Semantic canonicalizer for Knowledge Compiler v6.7.

Merges attributes from a new extraction into an existing canonical node,
preventing graph fragmentation when the same concept is extracted with
slightly different descriptions across multiple document chunks.
"""
import logging
from typing import Any, Dict

class Canonicalizer:
    def __init__(self, graph_store: Any, vector_store: Any) -> None:
        self.graph_store = graph_store
        self.vector_store = vector_store
        self.logger = logging.getLogger("Canonicalizer")

    def merge_nodes(self, existing_id: str, new_node: Any) -> None:
        """
        Merges attributes of a new extraction into an existing canonical node.
        Prevents graph fragmentation by consolidating descriptions and metadata.
        """
        existing_context = self.graph_store.get_concept_context(existing_id)
        if not existing_context:
            self.logger.warning(f"Merge failed: Node '{existing_id}' not found in store.")
            return
            
        existing_data = existing_context.get("node", {})
        node_type = existing_context.get("type", "concept")

        # 1. Consensus-Based Attribute Merging
        if hasattr(new_node, 'aliases') and new_node.aliases:
            existing_aliases = set(existing_data.get("aliases", []))
            existing_aliases.update(new_node.aliases)
            existing_data["aliases"] = list(existing_aliases)
            
        for attr in ["description", "problem", "symptom", "solution", "fix"]:
            if hasattr(new_node, attr):
                new_val = getattr(new_node, attr)
                old_val = existing_data.get(attr, "")
                if len(new_val) > len(old_val):
                    existing_data[attr] = new_val

        # 2. Update Importance and Provenance
        if hasattr(new_node, 'importance'):
            existing_data["importance"] = (existing_data.get("importance", 0.5) + new_node.importance) / 2
            
        if hasattr(new_node, 'domain') and new_node.domain != "general_engineering":
            existing_data["domain"] = new_node.domain
            
        # v6.6 FIX: Preserve Grounded Authority tags
        if hasattr(new_node, 'layer') and new_node.layer != "rtl":
            existing_data["layer"] = new_node.layer
            
        if hasattr(new_node, 'functional_role') and new_node.functional_role:
            existing_data["functional_role"] = new_node.functional_role

        # 3. Synchronise both persistent stores.
        # BUG FIX: method is upsert_nodes_batch (not add_nodes_batch) and expects
        # the tuple order (node_id, data_dict, node_type), not (id, type, data).
        self.graph_store.upsert_nodes_batch([(existing_id, existing_data, node_type)])
        self.vector_store.upsert_node(existing_id, existing_data, node_type)
        self.logger.debug(f"Successfully merged metadata into canonical node: {existing_id}")