"""
Handles the merging of knowledge from multiple sources into a single canonical node.
Prevents information loss during the deduplication phase.
"""

import json
from typing import Any, Dict, List, Set

class Canonicalizer:
    def __init__(self, graph_store: Any, vector_store: Any) -> None:
        self.graph_store = graph_store
        self.vector_store = vector_store

    def merge_nodes(self, existing_id: str, new_node: Any) -> None:
        """
        Retrieves an existing node, merges it with new IR data, and updates both stores.
        """
        # 1. Retrieve current data
        context = self.graph_store.get_concept_context(existing_id)
        if not context:
            return
            
        existing_data = context["node"]
        new_data = new_node.model_dump()

        # 2. Perform Intelligent Merging
        merged_desc = existing_data.get("description", "")
        new_desc = new_data.get("description", "")
        if new_desc and new_desc not in merged_desc:
            merged_desc = f"{merged_desc} | {new_desc}".strip(" | ")

        merged_aliases = list(set(existing_data.get("aliases", []) or []) | set(new_data.get("aliases", []) or []))
        merged_domains = list(set(existing_data.get("domain", []) or []) | set(new_data.get("domain", []) or []))
        merged_importance = max(existing_data.get("importance", 0.0), new_data.get("importance", 0.0))

        # 3. Update the existing data structure
        existing_data["description"] = merged_desc
        existing_data["aliases"] = merged_aliases
        existing_data["domain"] = merged_domains
        existing_data["importance"] = merged_importance

        # 4. Persist back to SQLite
        self.graph_store._upsert_node(existing_id, context["type"], json.dumps(existing_data))
        
        # 5. Sync updated vector to Qdrant
        text_to_embed = f"{existing_data.get('name', '')} {merged_desc}"
        self.vector_store._upsert_node(existing_id, text_to_embed, existing_data)
        
        print(f"    [CANONICALIZER] Enriched existing node '{existing_data.get('name')}' with new source data.")