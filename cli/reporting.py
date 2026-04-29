"""
CLI reporting utilities: graph statistics display and integrity snapshots.

Writes JSON append-only integrity reports and prints a formatted summary
of graph health metrics (node count, density, isolated node list) to stdout.

# TODO(v6.8): Add a `--watch` mode that tails the report.json and prints
# diffs after each ingestion run for live monitoring of graph growth.
"""
import json
import logging
import os
from datetime import datetime
from typing import Any, Dict

logger = logging.getLogger("cli.reporting")


def export_integrity_report(stats: Dict[str, Any], output_path: str) -> None:
    """Appends a timestamped integrity snapshot to the JSON report file.

    The report file is an append-only JSON array so build history is preserved
    across multiple runs. Handles corrupt or missing files gracefully.
    """
    entry = {
        "timestamp": datetime.now().isoformat(),
        "metrics": {
            "total_nodes": stats["total_nodes"],
            "total_edges": stats["total_edges"],
            "isolated_nodes": stats["isolated_count"],
            "graph_density": round(stats["density"], 6),
            "connectivity_ratio": (
                round(stats["connected_count"] / stats["total_nodes"], 4)
                if stats["total_nodes"] > 0
                else 0
            ),
        },
    }

    history = []
    if os.path.exists(output_path):
        try:
            with open(output_path, "r", encoding="utf-8") as fh:
                loaded = json.load(fh)
                history = loaded if isinstance(loaded, list) else []
        except (json.JSONDecodeError, OSError) as e:
            logger.warning(f"Could not read existing report ({e}); starting fresh.")

    history.append(entry)

    try:
        with open(output_path, "w", encoding="utf-8") as fh:
            json.dump(history, fh, indent=2)
        print(f"[REPORT] Integrity snapshot saved to {output_path}")
    except OSError as e:
        logger.error(f"Failed to write integrity report: {e}")


def print_graph_stats(graph_store: Any) -> None:
    """Prints a human-readable graph health summary to stdout."""
    try:
        stats = graph_store.get_connectivity_stats()
    except Exception as e:
        print(f"[ERROR] Could not retrieve graph statistics: {e}")
        return

    print("\n" + "=" * 40 + "\n       KNOWLEDGE INTEGRATION STATS\n" + "=" * 40)
    print(f"Total Nodes:      {stats['total_nodes']}")
    print(f"Total Edges:      {stats['total_edges']}")
    print(f"Graph Density:    {stats['density']:.4f}")
    print("-" * 40)
    print(f"Connected Nodes:  {stats['connected_count']}")
    print(f"Isolated Nodes:   {stats['isolated_count']}")

    if stats["isolated_count"] > 0:
        print("\n[!] Isolated Concept IDs (consider rebuilding with --densify):")
        for node_id in stats["isolated_node_ids"][:10]:
            print(f"  - {node_id}")
        if stats["isolated_count"] > 10:
            print(f"  ... and {stats['isolated_count'] - 10} more.")

    print("=" * 40 + "\n")
