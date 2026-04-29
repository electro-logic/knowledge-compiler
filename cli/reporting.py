"""
CLI reporting utilities: graph statistics, quality diagnostics, and export.

Writes JSON append-only integrity reports, prints graph health summaries,
exports the full graph to JSON for offline debugging, and prints diagnostic
tables (edge type distribution, gravity nodes, contradicts edges, weight tiers).

# TODO(v6.8): Add a `--watch` mode that tails the report.json and prints
# diffs after each ingestion run for live monitoring of graph growth.
"""
import json
import logging
import os
import sqlite3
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


def export_graph(db_path: str, output_path: str) -> None:
    """Exports the full knowledge graph from SQLite to a JSON file.

    Includes _node_type, consensus weight, and citation_count on every record
    so the export can be used for offline debugging and LLM context sharing.
    """
    if not os.path.exists(db_path):
        print(f"[ERROR] Database '{db_path}' not found. Run ingestion first.")
        return

    export_data: Dict[str, Any] = {
        "metadata": {"node_count": 0, "edge_count": 0},
        "nodes": [],
        "edges": [],
    }

    try:
        with sqlite3.connect(db_path) as conn:
            cursor = conn.cursor()

            cursor.execute("SELECT id, type, data FROM nodes")
            for node_id, node_type, raw_data in cursor.fetchall():
                node_data = json.loads(raw_data)
                node_data["_node_type"] = node_type
                export_data["nodes"].append(node_data)

            cursor.execute(
                "SELECT id, source, target, relation, data, weight, citation_count FROM edges"
            )
            for edge_id, source, target, relation, raw_data, weight, citation_count in cursor.fetchall():
                edge_data = json.loads(raw_data)
                export_data["edges"].append({
                    "id": edge_id,
                    "source": source,
                    "target": target,
                    "relation": relation,
                    "weight": weight,
                    "citation_count": citation_count,
                    "evidence_ids": edge_data.get("evidence_ids", []),
                })

        export_data["metadata"]["node_count"] = len(export_data["nodes"])
        export_data["metadata"]["edge_count"] = len(export_data["edges"])

        with open(output_path, "w", encoding="utf-8") as fh:
            json.dump(export_data, fh, indent=2)

        print(
            f"[EXPORT] {export_data['metadata']['node_count']} nodes, "
            f"{export_data['metadata']['edge_count']} edges → {output_path}"
        )
    except Exception as e:
        logger.error(f"Graph export failed: {e}")
        print(f"[ERROR] Graph export failed: {e}")


def print_quality_diagnostics(graph_store: Any) -> None:
    """Prints diagnostic tables to help debug answer quality issues.

    Shows: edge type distribution, top citation-count nodes (gravity sources),
    all contradicts edges, consensus weight tier breakdown, and isolated nodes.
    """
    try:
        with sqlite3.connect(graph_store.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()

            print("\n" + "=" * 50)
            print("            QUALITY DIAGNOSTICS")
            print("=" * 50)

            # 1. Edge type distribution
            cursor.execute(
                "SELECT relation, COUNT(*) as cnt FROM edges GROUP BY relation ORDER BY cnt DESC"
            )
            relation_rows = cursor.fetchall()
            total_edges = sum(r["cnt"] for r in relation_rows)

            print(f"\n[1] Edge Type Distribution (total: {total_edges})")
            for row in relation_rows[:15]:
                pct = row["cnt"] / total_edges * 100 if total_edges > 0 else 0
                bar = "█" * max(1, int(pct / 3))
                print(f"  {row['relation']:32s} {row['cnt']:4d} ({pct:5.1f}%) {bar}")

            # 2. Top nodes by aggregated citation count — these dominate BFS traversal
            cursor.execute("""
                SELECT node_id, SUM(citations) AS total FROM (
                    SELECT source AS node_id, SUM(citation_count) AS citations FROM edges GROUP BY source
                    UNION ALL
                    SELECT target AS node_id, SUM(citation_count) AS citations FROM edges GROUP BY target
                ) GROUP BY node_id ORDER BY total DESC LIMIT 12
            """)
            top_nodes = cursor.fetchall()
            print("\n[2] Top 12 Nodes by Citation Count  (potential gravity sources)")
            for row in top_nodes:
                print(f"  {row['node_id']:48s}  {row['total']:4d}")

            # 3. All contradicts edges — cross-domain conflict signals
            cursor.execute("""
                SELECT source, target, weight, citation_count, source_files
                FROM edges WHERE relation = 'contradicts' ORDER BY weight DESC
            """)
            conflict_rows = cursor.fetchall()
            print(f"\n[3] Contradicts Edges  ({len(conflict_rows)} total)")
            if conflict_rows:
                for row in conflict_rows:
                    try:
                        n_files = len(json.loads(row["source_files"] or "[]"))
                    except Exception:
                        n_files = 0
                    print(
                        f"  {row['source']:34s} ↔ {row['target']:34s}"
                        f"  w={row['weight']:.3f}  cit={row['citation_count']}  files={n_files}"
                    )
            else:
                print("  (none)")

            # 4. Consensus weight tier breakdown
            cursor.execute("SELECT weight FROM edges")
            weights = [r[0] for r in cursor.fetchall()]
            if weights:
                high = sum(1 for w in weights if w >= 0.8)
                med  = sum(1 for w in weights if 0.5 <= w < 0.8)
                low  = sum(1 for w in weights if w < 0.5)
                n = len(weights)
                print(f"\n[4] Consensus Weight Distribution  (total: {n})")
                print(f"  High   (≥0.80): {high:4d}  ({high/n*100:.1f}%)")
                print(f"  Medium (0.50–0.79): {med:4d}  ({med/n*100:.1f}%)")
                print(f"  Low    (<0.50): {low:4d}  ({low/n*100:.1f}%)")

            # 5. Isolated nodes — extraction orphans with no surviving edges
            cursor.execute("SELECT id FROM nodes")
            all_ids = {row[0] for row in cursor.fetchall()}
            cursor.execute(
                "SELECT DISTINCT source FROM edges UNION SELECT DISTINCT target FROM edges"
            )
            connected_ids = {row[0] for row in cursor.fetchall()}
            isolated = sorted(all_ids - connected_ids)
            print(f"\n[5] Isolated Nodes: {len(isolated)} of {len(all_ids)}")
            for nid in isolated[:10]:
                print(f"  - {nid}")
            if len(isolated) > 10:
                print(f"  ... and {len(isolated) - 10} more.")

            print("=" * 50 + "\n")

    except Exception as e:
        print(f"[ERROR] Quality diagnostics failed: {e}")
        logger.error(f"Quality diagnostics failed: {e}")
