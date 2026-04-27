"""
Semantic Canonicalizer for Knowledge Compiler.
v5.4: Removed KnowledgeLayer Enum dependency and unified multi-attribute merging.
"""
import logging
from typing import Any, Dict, Optional

class Canonicalizer:
    def __init__(self, graph_store: Any, vector_store: Any) -> None:
        self.graph_store = graph_store
        self.vector_store = vector_store
        self.logger = logging.getLogger("Canonicalizer")

    def merge_nodes(self, existing_id: str, new_node: Any) -> None:
        """
        Merges attributes of a new extraction into an existing canonical node.
        Prevents graph fragmentation by consolidating descriptions and citations.
        """
        # Retrieve the existing metadata from SQLite [cite: 242-243]
        existing_context = self.graph_store.get_concept_context(existing_id)
        if not existing_context:
            self.logger.warning(f"Merge failed: Node '{existing_id}' not found in store.")
            return

        existing_data = existing_context.get("node", {})
        node_type = existing_context.get("type", "concept")

        # 1. Consensus-Based Attribute Merging [cite: 243-245]
        # We append new aliases and keep the longest (most descriptive) text
        if hasattr(new_node, 'aliases') and new_node.aliases:
            existing_aliases = set(existing_data.get("aliases", []))
            existing_aliases.update(new_node.aliases)
            existing_data["aliases"] = list(existing_aliases)

        # Update description/problem/symptom if the new version is more detailed
        for attr in ["description", "problem", "symptom", "solution", "fix"]:
            if hasattr(new_node, attr):
                new_val = getattr(new_node, attr)
                old_val = existing_data.get(attr, "")
                if len(new_val) > len(old_val):
                    existing_data[attr] = new_val

        # 2. Update Importance and Provenance [cite: 350-351]
        if hasattr(new_node, 'importance'):
            # Weighted average for importance (consensus increases priority)
            existing_data["importance"] = (existing_data.get("importance", 0.5) + new_node.importance) / 2
        
        # Track the latest domain provenance
        if hasattr(new_node, 'domain') and new_node.domain != "general_engineering":
            existing_data["domain"] = new_node.domain

        # 3. Synchronize both persistent stores [cite: 245-246]
        # Update SQLite with the merged JSON blob
        self.graph_store.add_nodes_batch([(existing_id, node_type, existing_data)])
        
        # Update Vector Store to ensure semantic searches find the latest metadata
        self.vector_store.upsert_node(existing_id, existing_data, node_type)
        
        self.logger.debug(f"Successfully merged metadata into canonical node: {existing_id}")