"""
Entity Canonicalizer for Knowledge Compiler.
v5.0: Implemented hierarchical attribute merging and canonical root ID synchronization.
"""
import json
import logging
from typing import Any, Dict, List, Set, Optional
from ir.schema import KnowledgeLayer, ConceptNode, PatternNode, FailureNode

class Canonicalizer:
    def __init__(self, graph_store: Any, vector_store: Any) -> None:
        self.graph_store = graph_store
        self.vector_store = vector_store
        self.logger = logging.getLogger("Canonicalizer")

    def merge_nodes(self, existing_id: str, new_node: Any) -> None:
        """
        Merges new node data into an existing canonical record and updates persistence layers.
        """
        context = self.graph_store.get_concept_context(existing_id)
        if not context or "node" not in context:
            self.logger.warning(f"Merge failed: Node '{existing_id}' not found in store.")
            return

        existing_data = context["node"]
        new_data = new_node.model_dump()
        node_type = context["type"]

        # 1. Perform Intelligent Metadata Merging
        merged_meta = self._merge_metadata(existing_data, new_data)
        
        # 2. Synchronize Canonical ID
        # If the existing node doesn't have a canonical_id, it becomes its own root
        if not merged_meta.get("canonical_id"):
            merged_meta["canonical_id"] = existing_id

        # 3. Handle Layer Hierarchy Stability
        # We preserve the layer of the existing node to prevent 'layer drift' during ingestion
        merged_meta["layer"] = existing_data.get("layer", new_data.get("layer"))

        # 4. Persist Updates to SQLite
        try:
            self.graph_store.add_nodes_batch([(existing_id, node_type, merged_meta)])
        except Exception as error:
            self.logger.error(f"Failed to persist merged node {existing_id} to SQLite: {error}")
            return

        # 5. Sync Updated Vector to Qdrant
        try:
            self.vector_store.upsert_node(existing_id, merged_meta, node_type)
        except Exception as error:
            self.logger.error(f"Failed to sync merged node {existing_id} to Qdrant: {error}")

        self.logger.info(f"[CANONICALIZER] Successfully merged '{new_data.get('name')}' into root '{existing_id}'")

    def _merge_metadata(self, existing: Dict[str, Any], new: Dict[str, Any]) -> Dict[str, Any]:
        """Unions attributes between two semantic matches using field-specific logic."""
        
        # Union of Descriptions
        existing_desc = str(existing.get("description", ""))
        new_desc = str(new.get("description", ""))
        if new_desc and new_desc not in existing_desc:
            merged_desc = f"{existing_desc} | {new_desc}".strip(" | ")
        else:
            merged_desc = existing_desc

        # Union of Aliases
        merged_aliases = list(set(existing.get("aliases", []) or []) | set(new.get("aliases", []) or []))

        # Damped Importance Accumulation (Max scaling)
        merged_importance = max(float(existing.get("importance", 0.5)), float(new.get("importance", 0.5)))

        # Preserve the most descriptive name (longest string often has more context)
        merged_name = existing.get("name", "")
        if len(new.get("name", "")) > len(merged_name):
            merged_name = new["name"]

        # Final Metadata Assembly
        merged = existing.copy()
        merged.update({
            "name": merged_name,
            "description": merged_desc,
            "aliases": merged_aliases,
            "importance": merged_importance,
            "domain": existing.get("domain") or new.get("domain"),
            "sub_type": existing.get("sub_type") or new.get("sub_type"),
            "canonical_id": existing.get("canonical_id") or new.get("canonical_id")
        })

        # Merge specific attributes for Patterns/Failures
        for key in ["problem", "solution", "symptom", "root_cause", "fix"]:
            if key in new and new[key]:
                if key not in existing or not existing[key]:
                    merged[key] = new[key]
                elif new[key] not in existing[key]:
                    merged[key] = f"{existing[key]} | {new[key]}"

        # Merge List-based attributes (tradeoffs, related_concepts)
        for key in ["tradeoffs", "related_concepts"]:
            if key in new:
                merged[key] = list(set(existing.get(key, []) or []) | set(new.get(key, []) or []))

        return merged