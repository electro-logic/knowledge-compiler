"""
Handles the merging of knowledge from multiple sources into a single canonical node.
Prevents information loss during the deduplication phase.
"""

import json
from typing import Any, Dict, List, Set

class Canonicalizer:
    def __init__(self, graph_store: Any) -> None:
        self.graph_store = graph_store

    def merge_nodes(self, existing_id: str, new_node: Any) -> None:
        """
        Retrieves an existing node, merges it with new IR data, and updates the store.
        """
        # 1. Retrieve current data
        context = self.graph_store.get_concept_context(existing_id)
        if not context:
            return
            
        existing_data = context["node"]
        new_data = new_node.model_dump()

        # 2. Perform Intelligent Merging
        # Descriptions: Join with a separator to preserve both authors' perspectives
        merged_desc = existing_data.get("description", "")
        new_desc = new_data.get("description", "")
        if new_desc and new_desc not in merged_desc:
            merged_desc = f"{merged_desc} | {new_desc}".strip(" | ")

        # Aliases & Domains: Set union to keep all unique tags
        merged_aliases = list(set(existing_data.get("aliases", []) or []) | set(new_data.get("aliases", []) or []))
        merged_domains = list(set(existing_data.get("domain", []) or []) | set(new_data.get("domain", []) or []))

        # Importance: Keep the highest signal (if one author thinks it's critical, it probably is)
        merged_importance = max(existing_data.get("importance", 0.0), new_data.get("importance", 0.0))

        # 3. Update the existing data structure
        existing_data["description"] = merged_desc
        existing_data["aliases"] = merged_aliases
        existing_data["domain"] = merged_domains
        existing_data["importance"] = merged_importance

        # 4. Persist the "Enriched" node back to SQLite
        # We reuse the ID to maintain existing edge relationships in the graph
        self.graph_store._upsert_node(existing_id, context["type"], json.dumps(existing_data))
        print(f"    [CANONICALIZER] Enriched existing node '{existing_data.get('name')}' with new source data.")