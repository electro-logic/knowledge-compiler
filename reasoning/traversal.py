"""
Graph traversal and consensus-boosted node retrieval for the reasoning engine.

Responsible for: vector search, candidate scoring with functional-role bias,
and fetching the decayed BFS subgraph from the SQLite store.
"""
import logging
import math
from typing import Any, Dict, List, Set, Tuple


class GraphTraversal:
    """Fetches the evidence subgraph used by the ReasoningEngine.

    Separating traversal from orchestration allows independent testing and
    future replacement of the BFS strategy without touching synthesis logic.
    """

    def __init__(
        self,
        graph_store: Any,
        vector_store: Any,
        *,
        top_k_candidates: int = 12,
        max_depth: int = 4,
        weight_decay: float = 0.90,
    ) -> None:
        self.graph_store = graph_store
        self.vector_store = vector_store
        self.top_k_candidates = top_k_candidates
        self.max_depth = max_depth
        self.weight_decay = weight_decay
        self.logger = logging.getLogger("GraphTraversal")

    # ── Public API ────────────────────────────────────────────────────────────

    def get_entry_nodes(
        self,
        entities: List[str],
        query: str,
        target_role: str | None,
    ) -> Set[str]:
        """Returns the top-10 consensus-boosted candidate node IDs.

        Scores combine vector similarity (40 %) and citation-based consensus
        (60 %) so well-supported nodes outrank purely text-similar but noisy ones.
        A functional-role boost / penalty prevents semantic cross-contamination
        (e.g., reset-tagged nodes polluting a power-domain query).
        """
        candidates = []
        search_targets = entities if entities else [query]
        for target in search_targets:
            hits = self.vector_store.search(target, top_k=self.top_k_candidates)
            candidates.extend(hits)

        if not candidates:
            return set()

        # Load all edges once so scoring doesn't trigger N full table scans.
        cached_edges = self.graph_store.get_all_edges()

        scored_ids: List[Tuple[str, float]] = []
        seen: Set[str] = set()

        for cand in candidates:
            node_id = cand["id"]
            if node_id in seen:
                continue
            seen.add(node_id)

            consensus = self._get_consensus_metrics(node_id, cached_edges)
            score = (cand.get("score", 0.5) * 0.4) + (consensus * 0.6)
            score = self._apply_role_bias(score, node_id, target_role)
            scored_ids.append((node_id, score))

        scored_ids.sort(key=lambda x: x[1], reverse=True)
        return {item[0] for item in scored_ids[:10]}

    def get_subgraph(
        self, entry_node_ids: List[str], direction: str
    ) -> Dict[str, Any]:
        """Delegates to SQLiteGraphStore for the decayed BFS walk."""
        return self.graph_store.get_decayed_subgraph(
            start_node_ids=entry_node_ids,
            max_depth=self.max_depth,
            decay_factor=self.weight_decay,
            direction=direction,
        )

    # ── Private helpers ───────────────────────────────────────────────────────

    def _apply_role_bias(
        self, score: float, node_id: str, target_role: str | None
    ) -> float:
        """Boosts matching roles and penalises reset nodes in power queries."""
        if not target_role:
            return score
        node_lower = node_id.lower()
        if target_role in node_lower:
            return score * 1.5
        # Prevent "reset" gravity from dominating unrelated power queries.
        if "reset" in node_lower and target_role == "power":
            return score * 0.1
        return score

    def _get_consensus_metrics(
        self, node_id: str, cached_edges: List[Dict]
    ) -> float:
        """Returns a log-scaled score [0, 1] based on total edge citations."""
        try:
            node_edges = [
                e for e in cached_edges
                if e["source"] == node_id or e["target"] == node_id
            ]
            if not node_edges:
                return 0.0
            total_citations = sum(e.get("citation_count", 1) for e in node_edges)
            return min(1.0, math.log1p(total_citations) / 5.0)
        except Exception:
            return 0.0
