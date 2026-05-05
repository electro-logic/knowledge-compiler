"""
Evidence matrix generation for synthesis prompts.

Converts validated subgraph nodes and edges into a Markdown table injected into
the final LLM synthesis prompt. Domain conflicts are surfaced first so the
reasoning model resolves them before processing causal support chains.

Contradicts edges are gated by entry_node_ids: only conflicts whose source or
target was directly retrieved by the vector search are shown. This prevents
high-citation peripheral concepts (e.g. clock_gating) from bleeding their
domain conflict into every answer regardless of query topic.
"""
import json
import logging
from typing import Any, Dict, List, Optional, Set


class EvidenceFormatter:
    """Generates the Markdown Evidence Matrix from a validated subgraph.

    The matrix has two sections:
    1. DOMAIN CONFLICTS DETECTED — `contradicts` edges shown first.
    2. CAUSAL EVIDENCE — top-10 non-conflict edges by citation count.

    Showing conflicts before causes forces the synthesis LLM to apply
    arbitration rules before it processes supporting evidence.

    # TODO(v6.8): Add a PROVENANCE TRACE section that maps each claim back
    # to the specific source_files that contributed to its edge weight.
    """

    def __init__(self) -> None:
        self.logger = logging.getLogger("EvidenceFormatter")

    def format(
        self,
        nodes: List[Dict],
        edges: List[Dict],
        entry_node_ids: Optional[Set[str]] = None,
    ) -> str:
        """Returns the full Markdown evidence matrix string.

        entry_node_ids gates contradicts edges: a domain conflict is only
        included when its source or target was directly retrieved by the vector
        search for this query.  Without this filter, high-citation peripheral
        nodes bleed their contradicts edges into every answer regardless of
        topic.
        """
        node_map: Dict[str, str] = {
            n["id"]: n.get("name", n["id"]) for n in nodes
        }
        sorted_edges = sorted(
            edges, key=lambda x: (-x.get("citation_count", 0), x.get("id", ""))
        )
        conflict_edges = [e for e in sorted_edges if e.get("relation") == "contradicts"]
        causal_edges = [e for e in sorted_edges if e.get("relation") != "contradicts"]

        # Gate contradicts to query-relevant conflicts only.
        if entry_node_ids:
            conflict_edges = [
                e for e in conflict_edges
                if e.get("source") in entry_node_ids or e.get("target") in entry_node_ids
            ]

        lines = ["### KNOWLEDGE GRAPH EVIDENCE"]

        if conflict_edges:
            lines += self._format_conflicts(conflict_edges, node_map, nodes)

        lines += self._format_causal(causal_edges, node_map, entry_node_ids)
        return "\n".join(lines)

    # ── Private helpers ───────────────────────────────────────────────────────

    def _format_conflicts(
        self,
        conflict_edges: List[Dict],
        node_map: Dict[str, str],
        nodes: List[Dict],
    ) -> List[str]:
        """Renders the ⚠ DOMAIN CONFLICTS section."""
        node_lookup = {n["id"]: n for n in nodes}
        lines = [
            "\n### ⚠️ DOMAIN CONFLICTS DETECTED — Arbitration Required",
            "| Concept [Domain] | vs. | Alternative [Domain] | Context | Weight |",
            "| :--- | :---: | :--- | :--- | :--- |",
        ]
        for e in conflict_edges:
            src_name = node_map.get(e["source"], e["source"])
            tgt_name = node_map.get(e["target"], e["target"])
            src_dom = node_lookup.get(e["source"], {}).get("domain", "universal")
            tgt_dom = node_lookup.get(e["target"], {}).get("domain", "universal")
            raw_data = e.get("data", "{}")
            meta = json.loads(raw_data) if isinstance(raw_data, str) else raw_data
            scope = meta.get("context_scope", "Universal")
            weight = f"{float(e.get('weight', 1.0)):.2f}"
            lines.append(
                f"| {src_name} [{src_dom}] | **CONTRADICTS** "
                f"| {tgt_name} [{tgt_dom}] | {scope} | {weight} |"
            )
        return lines

    def _format_causal(
        self,
        causal_edges: List[Dict],
        node_map: Dict[str, str],
        entry_node_ids: Optional[Set[str]] = None,
    ) -> List[str]:
        """Renders the CAUSAL EVIDENCE section.

        Entry-node-adjacent edges are always included (they are the most directly
        relevant to the query).  Remaining budget is filled with the highest-citation
        edges from the broader subgraph.  This prevents citation gravity from drowning
        out low-citation but query-critical edges (e.g. TMR in a mini dataset where
        CDC nodes have 8× more citations).
        """
        if entry_node_ids:
            priority = [
                e for e in causal_edges
                if e.get("source") in entry_node_ids or e.get("target") in entry_node_ids
            ]
            seen_ids = {e["id"] for e in priority}
            filler = [e for e in causal_edges if e["id"] not in seen_ids]
            budget = max(15, len(priority) + 5)
            shown = priority + filler[: max(0, budget - len(priority))]
        else:
            shown = causal_edges[:15]

        lines = [
            "\n### CAUSAL EVIDENCE",
            "| Source Node | Relation | Target Node | Consensus Weight | Citations | Context Scope |",
            "| :--- | :--- | :--- | :--- | :--- | :--- |",
        ]
        for e in shown:
            src_name = node_map.get(e["source"], e["source"])
            tgt_name = node_map.get(e["target"], e["target"])
            rel = e["relation"].replace("_", " ")
            weight = f"{float(e.get('weight', 1.0)):.2f}"
            cites = e.get("citation_count", 1)
            raw_data = e.get("data", "{}")
            meta = json.loads(raw_data) if isinstance(raw_data, str) else raw_data
            scope = meta.get("context_scope", "Universal")
            lines.append(
                f"| {src_name} | {rel} | {tgt_name} | {weight} | {cites} | {scope} |"
            )
        return lines
