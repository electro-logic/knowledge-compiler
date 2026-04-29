"""
Structured law enforcement for the reasoning engine.

Prunes edges that violate domain physics or ontology rules defined in
domain_schema.json. Keeps `contradicts` edges inviolate — they carry the
cross-domain arbitration signal that synthesis depends on.
"""
import logging
from typing import Any, Dict, List, Set, Tuple


class LawEnforcer:
    """Applies domain schema structured laws to prune illegal edges.

    Two law types are evaluated in order:
    1. Hardcoded invariants (physics hierarchy, domain affinity gate).
    2. Machine-readable structured_laws from domain_schema.json.

    Keeping law enforcement in its own class lets new laws be added to the JSON
    without touching traversal or synthesis logic.

    # TODO(v6.8): Allow structured laws to carry a `min_confidence` threshold
    # so high-certainty edges can bypass suppression even when a contradiction exists.
    """

    def __init__(
        self,
        structured_laws: List[Dict[str, Any]],
        layers: Dict[str, Any],
    ) -> None:
        self.structured_laws = structured_laws
        # Convert each layer entry to its integer rank for fast comparison.
        self.layer_ranks: Dict[str, int] = {
            name: (
                info.get("rank", 3) if isinstance(info, dict) else int(info)
            )
            for name, info in layers.items()
        }
        self.logger = logging.getLogger("LawEnforcer")

    # ── Public API ────────────────────────────────────────────────────────────

    def enforce(
        self,
        nodes: List[Dict],
        edges: List[Dict],
        intent: str,
        query: str,
        entry_node_ids: Set[str] | None = None,
    ) -> Tuple[List[Dict], List[Dict]]:
        """Returns (surviving_nodes, surviving_edges) after law evaluation.

        Entry nodes are always preserved even if all their edges are pruned,
        preventing false 'topic not in graph' responses.
        """
        # Build a node map and annotate with layer rank for enforcement checks.
        valid_nodes: Dict[str, Dict] = {}
        for n in nodes:
            layer = n.get("layer", "rtl")
            n["_rank"] = self.layer_ranks.get(layer, 3)
            valid_nodes[n["id"]] = n

        # Pre-build the set of node IDs involved in any `contradicts` edge.
        # The FPGA-supremacy law needs this to know which nodes are contested.
        contradicted_ids: Set[str] = set()
        for e in edges:
            if e.get("relation") == "contradicts":
                contradicted_ids.add(e["source"])
                contradicted_ids.add(e["target"])

        query_lower = query.lower()
        radiation_context = "radiation" in query_lower

        valid_edges: List[Dict] = []
        for e in edges:
            src = valid_nodes.get(e["source"])
            tgt = valid_nodes.get(e["target"])
            if not src or not tgt:
                continue

            relation = e.get("relation", "")

            # `contradicts` edges are NEVER pruned — they carry arbitration signal.
            if relation == "contradicts":
                valid_edges.append(e)
                continue

            if self._is_hardcoded_violation(src, tgt, relation, intent, radiation_context):
                continue

            if self._is_structured_law_violation(src, tgt, relation, query_lower, contradicted_ids, e):
                continue

            valid_edges.append(e)

        # Collect surviving node IDs and always restore entry nodes.
        surviving_ids: Set[str] = set()
        for e in valid_edges:
            surviving_ids.add(e["source"])
            surviving_ids.add(e["target"])
        if entry_node_ids:
            surviving_ids.update(entry_node_ids)

        final_nodes = [n for n in valid_nodes.values() if n["id"] in surviving_ids]
        return final_nodes, valid_edges

    # ── Private helpers ───────────────────────────────────────────────────────

    def _is_hardcoded_violation(
        self,
        src: Dict,
        tgt: Dict,
        relation: str,
        intent: str,
        radiation_context: bool,
    ) -> bool:
        """Checks invariants that cannot be overridden by config."""
        # Law 1: Root-cause walks may only have physics/timing (rank ≤ 1) as causes.
        if intent == "root_cause" and relation == "causes" and src["_rank"] > 1:
            return True

        # Law 2: Aerospace domain affinity gate — mechanical nodes need very high
        # confidence to participate in radiation queries.
        if (
            radiation_context
            and src.get("domain") == "mechanical_logic"
            and float(src.get("weight", 0)) < 0.95
        ):
            return True

        return False

    def _is_structured_law_violation(
        self,
        src: Dict,
        tgt: Dict,
        relation: str,
        query_lower: str,
        contradicted_ids: Set[str],
        edge: Dict,
    ) -> bool:
        """Evaluates each structured law from domain_schema.json."""
        for law in self.structured_laws:
            cond = law.get("condition", {})

            # Condition type A: source node type check (e.g., no-phoenix law).
            if "source_node_type" in cond:
                if (
                    src.get("_node_type") in cond["source_node_type"]
                    and relation in cond.get("relation", [])
                ):
                    return True

            # Condition type B: functional role pair check.
            if "source_functional_role" in cond and "target_functional_role" in cond:
                if (
                    src.get("functional_role") in cond["source_functional_role"]
                    and tgt.get("functional_role") in cond["target_functional_role"]
                    and relation in cond.get("relation", [])
                ):
                    return True

            # Condition type C: FPGA supremacy — suppress ASIC curative edges
            # in FPGA-context queries when the node is involved in a `contradicts`.
            if "source_domain" in cond and "context_contains" in cond:
                if (
                    cond["context_contains"] in query_lower
                    and src.get("domain") in cond.get("source_domain", [])
                    and relation in cond.get("relation", [])
                    and cond.get("source_has_contradiction")
                    and edge["source"] in contradicted_ids
                ):
                    return True

        return False
