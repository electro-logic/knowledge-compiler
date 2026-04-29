"""
Evidence matrix generation for synthesis prompts.

Converts validated subgraph nodes and edges into a Markdown table injected into
the final LLM synthesis prompt. Domain conflicts are surfaced first so the
reasoning model resolves them before processing causal support chains.
"""
import json
import logging
from typing import Any, Dict, List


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

    def format(self, nodes: List[Dict], edges: List[Dict]) -> str:
        """Returns the full Markdown evidence matrix string."""
        node_map: Dict[str, str] = {
            n["id"]: n.get("name", n["id"]) for n in nodes
        }
        sorted_edges = sorted(
            edges, key=lambda x: x.get("citation_count", 0), reverse=True
        )
        conflict_edges = [e for e in sorted_edges if e.get("relation") == "contradicts"]
        causal_edges = [e for e in sorted_edges if e.get("relation") != "contradicts"]

        lines = ["### KNOWLEDGE GRAPH EVIDENCE"]

        if conflict_edges:
            lines += self._format_conflicts(conflict_edges, node_map, nodes)

        lines += self._format_causal(causal_edges, node_map)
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
        self, causal_edges: List[Dict], node_map: Dict[str, str]
    ) -> List[str]:
        """Renders the CAUSAL EVIDENCE section (top 10 edges)."""
        lines = [
            "\n### CAUSAL EVIDENCE",
            "| Source Node | Relation | Target Node | Consensus Weight | Citations | Context Scope |",
            "| :--- | :--- | :--- | :--- | :--- | :--- |",
        ]
        for e in causal_edges[:10]:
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
