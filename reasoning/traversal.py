"""
Graph traversal and consensus-boosted node retrieval for the reasoning engine.

Responsible for: vector search, candidate scoring with functional-role bias,
and fetching the decayed BFS subgraph from the SQLite store.
"""
import logging
import math
from concurrent.futures import ThreadPoolExecutor, as_completed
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
        search_targets = entities if entities else [query]

        # Qdrant searches are independent HTTP calls — run them in parallel.
        candidates: List[Dict] = []
        with ThreadPoolExecutor(max_workers=min(len(search_targets), 4)) as pool:
            futures = {
                pool.submit(self.vector_store.search, t, self.top_k_candidates): t
                for t in search_targets
            }
            for fut in as_completed(futures):
                try:
                    candidates.extend(fut.result())
                except Exception as e:
                    self.logger.warning(f"Vector search failed for '{futures[fut]}': {e}")

        if not candidates:
            return set()

        # Load all edges once so scoring doesn't trigger N full table scans.
        cached_edges = self.graph_store.get_all_edges()

        # Keep max score per node across all entity searches (as_completed order
        # is non-deterministic; first-seen deduplication would yield different scores
        # for the same node depending on which future completes first).
        best: Dict[str, float] = {}
        meta: Dict[str, Any] = {}

        for cand in candidates:
            node_id = cand["id"]
            metadata = cand.get("metadata", {})
            consensus = self._get_consensus_metrics(node_id, cached_edges)
            score = (cand.get("score", 0.5) * 0.4) + (consensus * 0.6)
            score = self._apply_role_bias(score, node_id, target_role, metadata)
            if score > best.get(node_id, -1.0):
                best[node_id] = score
                meta[node_id] = metadata

        # Sort descending by score, then ascending by node_id as tiebreaker so
        # equal-score nodes always appear in the same order (needed for cache stability).
        scored_ids: List[Tuple[str, float]] = sorted(
            best.items(), key=lambda x: (-x[1], x[0])
        )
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
        self,
        score: float,
        node_id: str,
        target_role: str | None,
        metadata: Dict | None = None,
    ) -> float:
        """Boosts nodes whose functional role matches the query's target role.

        Checks the node's actual functional_role metadata field first.  The old
        approach (checking if the role string appears in the node_id) was a no-op
        for most domain-specific nodes: "radiation_hardening" never appears in
        "pattern_triple_modular_redundancy" even though its role IS radiation_hardening.
        """
        if not target_role:
            return score
        node_role = (metadata or {}).get("functional_role") if metadata else None
        if node_role == target_role:
            return score * 1.5
        # Fallback for nodes where metadata is unavailable: substring check.
        if not node_role and target_role in node_id.lower():
            return score * 1.5
        # Suppress reset-domain gravity in power-domain queries.
        if "reset" in node_id.lower() and target_role == "power":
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
