"""
Semantic canonicalizer for Knowledge Compiler v7.2.

Merges attributes from a new extraction into an existing canonical node,
preventing graph fragmentation when the same concept is extracted with
slightly different descriptions across multiple document chunks.

v7.2 additions:
  - check_alias_conflicts(): detects overlapping aliases across nodes.
    Same-pillar overlap → deterministic merge by node_id.
    Cross-pillar overlap → logged to data/alias_conflicts.log; no auto-merge.
    Vector-similarity merging (>=0.90) remains active for prose nodes.
"""
import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

_ALIAS_CONFLICT_LOG = Path(__file__).resolve().parent.parent / "data" / "alias_conflicts.log"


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
                if new_val is None:
                    continue
                old_val = existing_data.get(attr) or ""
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

    # ── Alias-based conflict detection (v7.2) ────────────────────────────────

    def check_alias_conflicts(
        self,
        new_node_id: str,
        new_aliases: List[str],
        new_pillar: Optional[str],
    ) -> List[Tuple[str, str, str]]:
        """Checks whether the new node's aliases collide with any existing node.

        Returns a list of (existing_node_id, conflicting_alias, conflict_type)
        where conflict_type is "same_pillar" or "cross_pillar".

        - same_pillar: the caller should merge the two nodes deterministically.
        - cross_pillar: a warning is logged to data/alias_conflicts.log.
          The two nodes are left intact (no auto-merge).

        Vector-similarity merging for prose nodes is handled separately and
        remains unaffected by this method.
        """
        if not new_aliases:
            return []

        new_aliases_lower = {str(a).lower().strip() for a in new_aliases}
        conflicts: List[Tuple[str, str, str]] = []

        for existing in self.graph_store.get_all_nodes():
            existing_id = existing["id"]
            if existing_id == new_node_id:
                continue

            try:
                data = json.loads(existing.get("data") or "{}")
            except (json.JSONDecodeError, TypeError):
                data = {}

            existing_aliases_lower = {
                str(a).lower().strip() for a in data.get("aliases", [])
            }
            overlap = new_aliases_lower & existing_aliases_lower
            if not overlap:
                continue

            existing_pillar = data.get("pillar")
            for alias in overlap:
                if existing_pillar is None or new_pillar is None:
                    # One or both nodes lack a pillar (prose node) — safe to merge.
                    conflict_type = "same_pillar"
                elif existing_pillar == new_pillar:
                    conflict_type = "same_pillar"
                else:
                    conflict_type = "cross_pillar"
                    self._log_alias_conflict(new_node_id, existing_id, alias, new_pillar, existing_pillar)

                conflicts.append((existing_id, alias, conflict_type))

        return conflicts

    def _log_alias_conflict(
        self,
        node_a: str,
        node_b: str,
        alias: str,
        pillar_a: str,
        pillar_b: str,
    ) -> None:
        """Appends a cross-pillar alias conflict record to the conflict log."""
        _ALIAS_CONFLICT_LOG.parent.mkdir(parents=True, exist_ok=True)
        msg = (
            f"[AliasConflict] alias='{alias}' | "
            f"node_a={node_a} (pillar={pillar_a}) | "
            f"node_b={node_b} (pillar={pillar_b})\n"
        )
        with _ALIAS_CONFLICT_LOG.open("a", encoding="utf-8") as fh:
            fh.write(msg)
        self.logger.warning(
            "Cross-pillar alias conflict: '%s' shared by %s (%s) and %s (%s) — nodes left intact.",
            alias, node_a, pillar_a, node_b, pillar_b,
        )